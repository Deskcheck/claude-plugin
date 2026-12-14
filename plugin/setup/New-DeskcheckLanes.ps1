<#
.SYNOPSIS
  The lanes phase of the VM setup: the VMs runs go to (DESKCHECK-GUI-01..), cloned from the golden, and the [fleet]
  table of this machine's file. -Mode Show says what it would do; -Mode Write does it, elevated. Exit 0 shown or
  done; 1 refused; 2 usage.

.DESCRIPTION
  -Count is how many lanes there are to be. Each missing lane N up to -Count is created with
    clone-gui-vm.ps1 -Name DESKCHECK-GUI-NN -GuestIP 192.168.230.<10+N> -GuestRoot C:\deskcheck
  (a lane already there is kept, never removed; one without its golden-idle checkpoint is unfinished, and
  clone-gui-vm.ps1 runs for it again: it reuses the VM and takes the checkpoint). Then the [fleet] table of
  %ProgramData%\Deskcheck\deskcheck.local.toml gets vms_in_group and max_running_vms (the lanes there now; a table
  that holds any old name, vm_count or max_parallel, gets both under the old names, a new-name line of either
  turned into its old name, as older Deskcheck copies read only those), admin_user = 'Administrator' and
  credential_path (the golden phase's guest-admin.cred); every other key of that table, and every other table of
  the file, is kept byte for byte. The table is written after each lane cloned, so a clone that fails leaves the
  lanes made before it recorded (their count, processors and scaling).

  -Group names a lane group: its lanes are DESKCHECK-<G>-NN at the addresses of its ip_block, cloned from
  golden\<g>, and its table [fleet.groups.<g>] gets vms_in_group, max_running_vms (or the old names, as above),
  cores_per_vm, vm_prefix, admin_user, credential_path, guest_user, guest_root and checkpoint (Set-LanesFleetTable);
  [fleet] is not touched. A group holds 15 lanes at most (the default group 89). -CoresPerVm is the processors of
  each new lane: 0 (the default) is the group's recorded cores_per_vm, else 2. A count different from the recorded
  one while the group has lanes is refused (setup.cores_differ): a lane keeps its count; set-clone-vcpu.ps1 changes
  it (this script never runs it).

  -Scaling is the display scaling of a named group's lanes: 100, 125 or 150; 0 (the default) is the
  group's recorded scaling, else 100. Above 100 each new lane is cloned with clone-gui-vm.ps1 -ScalingPercent <n>
  (the guest takes it before golden-idle) and the group's table gets scaling = <n>. The default group runs at 100 %:
  a -Scaling for it is refused (setup.scaling_default_group). A scaling different from the recorded one while the
  group has lanes is refused (setup.scaling_differs): a lane keeps the scaling of its golden-idle.

  -RegionalFormat is the regional format of a named group's lanes: a specific culture name such as uk-UA;
  '' (the default) is the group's recorded regional_format, else none. Each new lane is cloned with
  clone-gui-vm.ps1 -RegionalFormat <name> (the guest takes it before golden-idle) and the group's table gets
  regional_format = '<name>'. The default group runs en-US: a -RegionalFormat for it is refused
  (setup.regional_format_default_group). A format different from the recorded one (or any, when none is recorded)
  while the group has lanes is refused (setup.regional_format_differs): a lane keeps the format of its golden-idle.

  -Mode Show (unelevated) prints (schema deskcheck.lanes-plan/4)
    {"schema", "group", "cores_per_vm", "scaling", "regional_format", "lanes": [existing], "create": [names], "create_addresses": [...],
     "unfinished": [names], "machine_file"}
  create holds the lanes to make and the unfinished ones to finish (unfinished names those).
  -Mode Write -ForUser -ResultPath -LogPath (elevated, Invoke-DeskcheckElevated.ps1 -Phase lanes) writes
    (schema deskcheck.phase-lanes/1) {"schema", "lanes": [...], "created": [...], "machine_file"}

  Refused: setup.no_golden (the golden phase first), setup.foreign_fleet, setup.no_deskcheck_source (no clone, in
  Show too when there is a lane to clone, so before the administrator prompt), setup.cores_differ,
  setup.scaling_default_group, setup.scaling_differs, setup.regional_format_default_group,
  setup.regional_format_differs, setup.count_over_capacity (more than
  Get-DeskcheckFleetCapacity.ps1 says this machine runs; details.capacity), setup.lanes_step_failed (a clone
  failed; details.lane, details.log), and the phase contract's setup.not_elevated, setup.other_admin.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File New-DeskcheckLanes.ps1 -Mode Show -Count 2
#>
param(
    # Show or Write.
    [string]$Mode = 'Show',
    # How many lanes there are to be.
    [int]$Count = 0,
    # Write: the account the phase works for.
    [string]$ForUser = '',
    # Write: where the result JSON goes.
    [string]$ResultPath = '',
    # Write: the transcript.
    [string]$LogPath = '',
    # The Deskcheck source, a clone or an unpacked release; default: as Find-DeskcheckSource (lib\SetupCommon.ps1) finds it.
    [string]$DeskcheckRoot = '',
    # The project being set up: the clone the plugin comes from is its source only when the project lies inside it;
    # '' = the current folder. Invoke-DeskcheckElevated passes its caller's folder (an elevated process starts elsewhere).
    [string]$ProjectRoot = '',
    # The lane group; '' is the default group (DESKCHECK-GUI-NN).
    [string]$Group = '',
    # Processors per new lane, 1 to 16; 0 = the group's recorded cores_per_vm, else 2.
    [int]$CoresPerVm = 0,
    # The display scaling of a named group's lanes: 100, 125 or 150; 0 = the group's recorded scaling, else 100.
    [int]$Scaling = 0,
    # The regional format of a named group's lanes, a specific culture name (uk-UA); '' = the group's recorded one, else none.
    [string]$RegionalFormat = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

# Dot-sourced (the tests): the library only.
if ($MyInvocation.InvocationName -eq '.') { return }

if ($Mode -notin @('Show', 'Write')) { Exit-Usage "-Mode is Show or Write: '$Mode'" }
if (-not (Test-GroupName $Group)) { Exit-Usage "not a lane group name: '$Group'" }
if ($CoresPerVm -ne 0 -and ($CoresPerVm -lt 1 -or $CoresPerVm -gt 16)) { Exit-Usage "-CoresPerVm is 1 to 16: $CoresPerVm" }
if ($Scaling -notin @(0, 100, 125, 150)) { Exit-Usage "-Scaling is 100, 125 or 150 (0: the group's recorded one): $Scaling" }
if (-not $Group -and $Scaling -in @(125, 150)) {
    Exit-Refused 'setup.scaling_default_group' 'the default group runs at 100 %: a scaling belongs to a named lane group (/deskcheck:golden -Group <g>, then /deskcheck:lanes)' ([ordered]@{ asked = $Scaling })
}
$askedFormat = ''
if ($RegionalFormat) {
    $askedFormat = [string](ConvertTo-RegionalFormatName $RegionalFormat)
    if (-not $askedFormat) { Exit-Usage "-RegionalFormat is a specific culture name such as uk-UA: '$RegionalFormat'" }
    if (-not $Group) {
        Exit-Refused 'setup.regional_format_default_group' 'the default group runs en-US: a regional format belongs to a named lane group (/deskcheck:golden -Group <g>, then /deskcheck:lanes)' ([ordered]@{ asked = $askedFormat })
    }
}
$maxLanes = if ($Group) { 15 } else { 89 }
if ($Count -lt 1 -or $Count -gt $maxLanes) { Exit-Usage "-Count is how many lanes there are to be, 1 to ${maxLanes}: $Count" }
if ($Mode -eq 'Write') {
    if (-not $ForUser -or -not $ResultPath -or -not $LogPath) { Exit-Usage '-Mode Write needs -ForUser, -ResultPath and -LogPath' }
    $script:PhaseResultPath = $ResultPath
    Assert-ElevatedAs $ForUser
    Start-Transcript -LiteralPath $LogPath -Append | Out-Null
}

$Paths = Get-FleetPathsOrRefuse $Group
if ($Mode -eq 'Write') { Initialize-MachineFolder $Paths $ForUser }
if ($Group -and $null -eq $Paths.ip_block) { Exit-Usage "lane group '$Group' has no ip_block of its own in its [fleet.groups.$Group] table (none, or another group's): run /deskcheck:golden for it" }
$global:LASTEXITCODE = 0
$stateJson = & (Join-Path $PSScriptRoot 'Get-DeskcheckFleetState.ps1') -Group $Group
if ($LASTEXITCODE) {
    # The state printed its own refusal; an elevated run's result file says so too, never nothing.
    $stateExit = $LASTEXITCODE
    if ((Test-Path variable:script:PhaseResultPath) -and $script:PhaseResultPath) {
        Write-PhaseResult $script:PhaseResultPath ([ordered]@{ code = 'setup.fleet_state'; message = "the fleet state refused (exit $stateExit): run Get-DeskcheckFleetState.ps1 -Group '$Group' to see why"; details = [ordered]@{ group = $Group; exit = $stateExit } })
    }
    exit $stateExit
}
$State = $stateJson | ConvertFrom-Json
if ($State.fleet -eq 'foreign') {
    Exit-Refused 'setup.foreign_fleet' 'this machine has a fleet this flow did not build: the setup never changes a hand-built fleet' $null
}
if (-not $State.golden) {
    Exit-Refused 'setup.no_golden' 'there is no golden image yet: run the golden phase (/deskcheck:golden) first' ([ordered]@{ golden = $Paths.golden })
}
# The group's lanes have the recorded count, or two when none is recorded (clone-gui-vm.ps1's default).
$was = if ($null -ne $State.cores_per_vm) { [int]$State.cores_per_vm } else { 2 }
$cores = if ($CoresPerVm) { $CoresPerVm } else { $was }
$haveLanes = @($State.lanes | ForEach-Object { [string]$_.name })
if ($haveLanes.Count -and $CoresPerVm -and $CoresPerVm -ne $was) {
    Exit-Refused 'setup.cores_differ' "the lanes of this group have $was processors each, not ${CoresPerVm}: a lane keeps its count; change it with set-clone-vcpu.ps1" ([ordered]@{
            group = $Group; recorded = $was; asked = $CoresPerVm; lanes = $haveLanes
            set_clone_vcpu = "set-clone-vcpu.ps1 -Vm $($haveLanes -join ',') -ProcessorCount $CoresPerVm" })
}
# The group's lanes run at the recorded scaling, or 100 % when none is recorded.
$wasScaling = if ($null -ne (Get-Property $State 'scaling')) { [int]$State.scaling } else { 100 }
$scale = if ($Scaling) { $Scaling } else { $wasScaling }
if ($haveLanes.Count -and $Scaling -and $Scaling -ne $wasScaling) {
    Exit-Refused 'setup.scaling_differs' "the lanes of this group run at $wasScaling %, not $Scaling %: a lane keeps the scaling of its golden-idle" ([ordered]@{
            group = $Group; recorded = $wasScaling; asked = $Scaling; lanes = $haveLanes })
}
# The group's lanes have the recorded regional format, or none. A culture name is compared as the culture spells it.
$wasFormat = Get-Property $State 'regional_format'
$format = if ($askedFormat) { $askedFormat } else { [string]$wasFormat }
if ($haveLanes.Count -and $askedFormat -and $askedFormat -ne [string]$wasFormat) {
    $recordedText = if ($wasFormat) { "run at $wasFormat" } else { 'have none recorded' }
    Exit-Refused 'setup.regional_format_differs' ("the lanes of this group $recordedText, not ${askedFormat}: a lane keeps the regional format of its golden-idle. " +
        "To change it, write regional_format = `"$askedFormat`" into the group's table, and for each lane (off " +
        "between runs), while no run holds it (Health shows no lease), restore its golden-idle - the one Get-VMSnapshot -VMName <lane> lists: " +
        "golden-idle, or golden-idle-new or -old after a re-take that stopped - and start it " +
        "(Restore-VMSnapshot -VMName <lane> -Name <the golden-idle checkpoint Get-VMSnapshot lists> " +
        "-Confirm:`$false; Start-VM <lane>), then run " +
        "take-golden-idle.ps1 -Force -RegionalFormat $askedFormat -Name <lane>") ([ordered]@{
            group = $Group; recorded = $wasFormat; asked = $askedFormat; lanes = $haveLanes })
}
$capacity = (& (Join-Path $PSScriptRoot 'Get-DeskcheckFleetCapacity.ps1') -Group $Group -CoresPerVm $cores) | ConvertFrom-Json
if ($Count -gt $capacity.vms) {
    Exit-Refused 'setup.count_over_capacity' "this machine runs $($capacity.vms) VMs at once (limited by $($capacity.limited_by)), not $Count" ([ordered]@{ count = $Count; capacity = $capacity })
}

$existing = @($State.lanes | ForEach-Object { [string]$_.name })
$unfinished = @($State.lanes | Where-Object { -not $_.golden_idle } | ForEach-Object { [string]$_.name })
$create = @()
$addresses = @()
for ($n = 1; $n -le $Count; $n++) {
    $name = $Paths.lane_prefix + $n.ToString('00')
    if ($existing -notcontains $name -or $unfinished -contains $name) { $create += $name; $addresses += (Get-LaneAddress $Paths $n) }
}
$clone = if ($create.Count) { Find-DeskcheckClone $DeskcheckRoot $ProjectRoot } else { '' }

if ($Mode -eq 'Show') {
    $out = [ordered]@{ schema = 'deskcheck.lanes-plan/4'; group = $Group; cores_per_vm = $cores; scaling = $scale; regional_format = $(if ($format) { $format } else { $null }); lanes = $existing; create = $create; create_addresses = $addresses
        unfinished = @($unfinished | Where-Object { $create -contains $_ }); machine_file = $Paths.machine_file }
    ConvertTo-AsciiJson (ConvertTo-Json -Compress -Depth 4 -InputObject $out)
    exit 0
}
# The lanes are cloned by the release's fleet script in this process: a lease keeps an install from replacing it meanwhile.
$script:ReleaseLease = Enter-ReleaseLease $clone

$cloneScript = Join-Path $clone 'fleet\Deskcheck.Fleet\scripts\clone-gui-vm.ps1'
# Above 100 % the clone sets the guest's scaling before it takes golden-idle; at 100 % it is called as before.
$scalingArgs = @{}
if ($scale -gt 100) { $scalingArgs.ScalingPercent = $scale; $scalingArgs.GuestUser = $Paths.console_user }
# A regional format is set the same way: on the console account, before golden-idle.
if ($format) { $scalingArgs.RegionalFormat = $format; $scalingArgs.GuestUser = $Paths.console_user }
# The group's table (vms_in_group, cores_per_vm, scaling, ...) for the lanes there now. Written after each lane that was
# cloned, so a clone that fails later leaves the lanes made before it recorded at their scaling and processors: a
# later run reads them from the table.
$writeTable = {
    param([string[]]$Lanes)
    if (-not (Test-Path -LiteralPath $Paths.machine_dir)) { New-Item -ItemType Directory -Force -Path $Paths.machine_dir | Out-Null }
    $text = if (Test-Path -LiteralPath $Paths.machine_file -PathType Leaf) { [IO.File]::ReadAllText($Paths.machine_file) } else { '' }
    $text = Set-LanesFleetTable $text $Paths $Lanes.Count $cores $scale $format
    [IO.File]::WriteAllText($Paths.machine_file, $text, (New-Object Text.UTF8Encoding($false)))
}
$made = @()
for ($i = 0; $i -lt $create.Count; $i++) {
    $lane = $create[$i]
    Write-Output "lane $lane at $($addresses[$i])"
    $global:LASTEXITCODE = 0
    try {
        & $cloneScript -Name $lane -GuestIP $addresses[$i] -GuestRoot $Paths.guest_root -GoldenPath $Paths.golden -VmRoot $Paths.vm_store `
            -SwitchName $Paths.switch -CredentialPath $Paths.credential -ProcessorCount $cores @scalingArgs
    }
    catch {
        Exit-Refused 'setup.lanes_step_failed' "clone-gui-vm.ps1 failed for $lane`: $($_.Exception.Message)" ([ordered]@{ lane = $lane; log = $LogPath })
    }
    if ($LASTEXITCODE) {
        Exit-Refused 'setup.lanes_step_failed' "clone-gui-vm.ps1 ended with exit code $LASTEXITCODE for $lane" ([ordered]@{ lane = $lane; log = $LogPath })
    }
    $made += $lane
    & $writeTable @($existing + $made | Sort-Object -Unique)
}

$lanes = @($existing + $create | Sort-Object -Unique)
& $writeTable $lanes
# The name the table holds the count under: an old one is kept (Set-FleetTable), and the line names what is there.
$written = Get-FleetGroupTable ([IO.File]::ReadAllText($Paths.machine_file)) $Group
$countKey = if ($written.Contains('vms_in_group')) { 'vms_in_group' } elseif ($written.Contains('vm_count')) { 'vm_count' } else { 'vms_in_group' }
Write-Output "$(if ($Group) { "[fleet.groups.$Group]" } else { '[fleet]' }) of $($Paths.machine_file): $countKey = $($lanes.Count)"

Write-PhaseResult $ResultPath ([ordered]@{ schema = 'deskcheck.phase-lanes/1'; lanes = $lanes; created = $create; machine_file = $Paths.machine_file })
Stop-Transcript | Out-Null
exit 0
