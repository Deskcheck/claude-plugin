<#
.SYNOPSIS
  Says how many fleet VMs this machine can run at once, and which resource limits them. Reads only. Exit 0.

.DESCRIPTION
  The host rules of fleet\README.md: a clone starts at 3 GB and may grow to 6 GB, keep 4 GB free above what
  running VMs hold; keep about 40 GB free on the disk of the clones, 10 GB per clone (its differencing disk grows,
  and the golden-idle memory state is saved beside it); -CoresPerVm cores per VM (default 2). A lane counts at the
  3 GB it starts with, not the 6 GB it may grow to (the maintainer's ruling, 2026-11-25: counted at 6 GB, the
  lanes of the other groups, Off or not, left no room for a new group on a 64 GB host; the growth is a risk he
  accepts, and the 4 GB reserve stays).

    memory  floor((free_mb + back_mb - 4096) / 3072)            back_mb: each running lane's memory counts back, at
                                                                 most 3072 MB for that lane (they count at 3 GB below), part
                                                                 of the answer
    disk    existing + floor((free_gb - 40) / 10)               on the drive of %ProgramData%\Deskcheck\vms (a
                                                                 group's <storage>\vms when its table sets one); the
                                                                 lanes already there have their space; the group's
                                                                 table may set disk_reserve_gb in place of 40
    cores   floor((logical - other_cores) / cores_per_vm)
                                                                 other_cores: the lanes of every other setup group,
                                                                 each at its group's cores_per_vm (absent = 2)
    memory  also less other_lanes: the VMs the other groups' lanes already take

  Each is never below 0. vms is the smallest; limited_by is that resource, a tie named in the order memory, disk,
  cores.

  previous: when the disk limits vms, the old goldens a golden build kept as <golden>.previous (keep_previous; one
  per setup group whose golden is there too, ReadOnly, a golden's size) on that drive, when deleting them would
  raise vms (a .previous without its golden is that group's only copy, after a build that failed: never named):
  {"files": [{"path", "size_gb"}], "size_gb", "vms_without_them"}; null otherwise. They hold no lane.

  Prints one JSON object (schema deskcheck.fleet-capacity/2):
    {"schema", "group", "vms", "limited_by": "memory"|"disk"|"cores", "existing",
     "memory": {"free_mb", "held_by_lanes_mb", "reserve_mb", "per_vm_mb", "vms"},
     "disk": {"path", "free_gb", "reserve_gb", "per_vm_gb", "vms"}, "cores": {"logical", "per_vm", "vms"},
     "others": {"lanes", "cores", "memory_mb"}, "previous"}
  group: -Group ('' = the default group). existing: this group's lanes (DESKCHECK-GUI-NN, or
  DESKCHECK-<G>-NN) there now. others: the lanes of every other setup group (the default group counts as
  one when -Group names a group), their cores and the memory they take (3072 MB each). Without Hyper-V, or without the right to read it, there are
  none and they hold nothing.

  DESKCHECK_SETUP_CAPACITY_FACTS names a JSON {free_mb, held_by_lanes_mb, free_gb, logical, existing,
  other_lanes, other_cores, back_mb} (the tests' seam; other_* default 0; back_mb absent = every held MB counts back;
  nothing is read from the machine then but the machine file and the old goldens of previous, in the machine
  folder DESKCHECK_SETUP_PROGRAMDATA names, else %ProgramData%).

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Get-DeskcheckFleetCapacity.ps1
#>
param(
    [string]$Group = '',
    [int]$CoresPerVm = 2
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

$ReserveMb = 4096
# What a clone starts with (clone-gui-vm.ps1 -MemoryStartupBytes 3GB), not the 6 GB dynamic memory may grow it to
# (the maintainer's ruling, 2026-11-25).
$PerVmMb = 3072
$ReserveGb = 40
$PerVmGb = 10
# The README's rule, measured: on a quiet golden 4 vCPUs started WpfDemo no faster and ran its cases
# slower (20 runs each, 2026-10-25), so -CoresPerVm defaults to 2.
if (-not (Test-GroupName $Group)) { Exit-Usage "not a lane group name: '$Group'" }
if ($CoresPerVm -lt 1 -or $CoresPerVm -gt 16) { Exit-Usage "-CoresPerVm must be 1 to 16: $CoresPerVm" }

$paths = Get-FleetPathsOrRefuse $Group
$store = $paths.vm_store
$drive = [IO.Path]::GetPathRoot($store)

# A machine whose disk cannot keep 40 GB free (a build server with one small data drive) sets its own reserve in the
# group's table (`[fleet]` for the default group): disk_reserve_gb (Get-FleetDiskReserveGb); any other value keeps 40,
# and stderr names it. Keep it at least the golden's disk chain plus its child disks (what the seal in build-golden.ps1
# wants free beside the lanes, about 30 GB for a 28 GB chain): a lower reserve gives lanes a seal on that drive then
# refuses.
$setReserve = Get-FleetDiskReserveGb $paths.machine_file $Group
if ($null -ne $setReserve) { $ReserveGb = $setReserve }

function Get-MachineFacts {
    # Every setup group other than -Group: the default group (when -Group names a group) and each machine-file table.
    $text = if (Test-Path -LiteralPath $paths.machine_file -PathType Leaf) { [IO.File]::ReadAllText($paths.machine_file) } else { '' }
    $groups = New-Object Collections.Generic.List[string]
    $groups.Add('')
    foreach ($g in @(Get-FleetGroupNames $text)) { if ((Test-GroupName $g) -and $g -ne '' -and -not $groups.Contains($g)) { $groups.Add($g) } }
    $vms = @()
    if (Get-Command Get-VM -ErrorAction SilentlyContinue) { $vms = @(Get-VM -ErrorAction SilentlyContinue) }
    $held = 0
    $back = 0
    $existing = 0
    $otherLanes = 0
    $otherCores = 0
    foreach ($g in $groups) {
        $lanes = @($vms | Where-Object { Test-LaneName $_.Name $g })
        foreach ($vm in $lanes) {
            if ([string]$vm.State -ne 'Running') { continue }
            $held += [long]$vm.MemoryAssigned
            # Each lane counts back at most the 3 GB it counts as, whatever the others hold.
            $back += [Math]::Min([long]$vm.MemoryAssigned, [long]$PerVmMb * 1MB)
        }
        if ($g -eq $Group) { $existing = $lanes.Count; continue }
        $cores = Get-TableCoresPerVm (Get-FleetGroupTable $text $g)
        if ($null -eq $cores) { $cores = 2 }
        $otherLanes += $lanes.Count
        $otherCores += $lanes.Count * $cores
    }
    $os = Get-CimInstance Win32_OperatingSystem
    $disk = Get-CimInstance Win32_LogicalDisk -Filter ("DeviceID='" + $drive.TrimEnd('\') + "'")
    [pscustomobject]@{
        free_mb          = [long]([long]$os.FreePhysicalMemory / 1024)
        held_by_lanes_mb = [long]($held / 1MB)
        back_mb          = [long]($back / 1MB)
        free_gb          = [long]([long]$disk.FreeSpace / 1GB)
        logical          = [int](Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors
        existing         = $existing
        other_lanes      = $otherLanes
        other_cores      = $otherCores
    }
}

function Get-Floor([double]$Value) {
    [int][Math]::Max(0, [Math]::Floor($Value))
}

$facts = if ($env:DESKCHECK_SETUP_CAPACITY_FACTS) {
    [IO.File]::ReadAllText($env:DESKCHECK_SETUP_CAPACITY_FACTS) | ConvertFrom-Json
}
else { Get-MachineFacts }

$otherLanes = if ($facts.PSObject.Properties['other_lanes']) { [int]$facts.other_lanes } else { 0 }
$otherCores = if ($facts.PSObject.Properties['other_cores']) { [int]$facts.other_cores } else { 0 }

# A running lane counts back at most what it counts as (3 GB): one grown to 6 GB still takes 6 GB when the new lanes
# start (were it counted back whole and taken off at 3 GB, four 6 GB lanes would make room for four lanes that do not
# fit), and each lane by its own memory, not the sum (a 6 GB and a 1 GB lane would give back 6 GB, not 4).
$backMb = if ($facts.PSObject.Properties['back_mb']) { [double]$facts.back_mb } else { [double]$facts.held_by_lanes_mb }
$memoryVms = Get-Floor ((([double]$facts.free_mb + $backMb - $ReserveMb) / $PerVmMb) - $otherLanes)
$diskVms = [int]$facts.existing + (Get-Floor (([double]$facts.free_gb - $ReserveGb) / $PerVmGb))
$coreVms = Get-Floor (([double]$facts.logical - $otherCores) / $CoresPerVm)

$vms = $memoryVms
$limitedBy = 'memory'
if ($diskVms -lt $vms) { $vms = $diskVms; $limitedBy = 'disk' }
if ($coreVms -lt $vms) { $vms = $coreVms; $limitedBy = 'cores' }

# The old goldens on the disk's drive: the default group's and each machine-file group's <golden>.previous, when that
# group's golden is there too (a build that failed after the move leaves the .previous its only copy). A group whose
# paths cannot be read (a storage key the phases refuse) is passed over: its refusal is its own phase's.
function Get-PreviousGoldens {
    $text = if (Test-Path -LiteralPath $paths.machine_file -PathType Leaf) { [IO.File]::ReadAllText($paths.machine_file) } else { '' }
    $found = New-Object Collections.Generic.List[object]
    $seen = @{}
    foreach ($g in @('') + @(Get-FleetGroupNames $text)) {
        if (-not (Test-GroupName $g)) { continue }
        try { $golden = (Get-FleetPaths $g).golden } catch { continue }
        $file = "$golden.previous"
        if ($seen.ContainsKey($file) -or [IO.Path]::GetPathRoot($file) -ne $drive) { continue }
        $seen[$file] = $true
        if ((Test-Path -LiteralPath $file -PathType Leaf) -and (Test-Path -LiteralPath $golden -PathType Leaf)) {
            $found.Add([pscustomobject]@{ path = $file; bytes = [long](Get-Item -LiteralPath $file -Force).Length })
        }
    }
    $found.ToArray()
}

$previous = $null
if ($limitedBy -eq 'disk') {
    $files = @(Get-PreviousGoldens)
    if ($files.Count) {
        $bytes = [long]0
        foreach ($f in $files) { $bytes += $f.bytes }
        $diskWithout = [int]$facts.existing + (Get-Floor ((([double]$facts.free_gb + $bytes / 1GB) - $ReserveGb) / $PerVmGb))
        $vmsWithout = [Math]::Min([Math]::Min($memoryVms, $coreVms), $diskWithout)
        # Named only when deleting them gives more VMs: a tie with the cores or memory gains nothing.
        if ($vmsWithout -gt $vms) {
            $previous = [ordered]@{
                files            = @($files | ForEach-Object { [ordered]@{ path = $_.path; size_gb = [Math]::Round($_.bytes / 1GB, 1) } })
                size_gb          = [Math]::Round($bytes / 1GB, 1)
                vms_without_them = $vmsWithout
            }
        }
    }
}

$out = [ordered]@{
    schema     = 'deskcheck.fleet-capacity/2'
    group      = $Group
    vms        = $vms
    limited_by = $limitedBy
    existing   = [int]$facts.existing
    memory     = [ordered]@{ free_mb = [long]$facts.free_mb; held_by_lanes_mb = [long]$facts.held_by_lanes_mb
        reserve_mb = $ReserveMb; per_vm_mb = $PerVmMb; vms = $memoryVms }
    disk       = [ordered]@{ path = $drive; free_gb = [long]$facts.free_gb; reserve_gb = $ReserveGb; per_vm_gb = $PerVmGb
        vms = $diskVms }
    cores      = [ordered]@{ logical = [int]$facts.logical; per_vm = $CoresPerVm; vms = $coreVms }
    others     = [ordered]@{ lanes = $otherLanes; cores = $otherCores; memory_mb = $otherLanes * $PerVmMb }
    previous   = $previous
}
ConvertTo-AsciiJson (ConvertTo-Json -Compress -Depth 5 -InputObject $out)
exit 0
