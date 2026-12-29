<#
.SYNOPSIS
  Says how far this machine's fleet is set up, and what comes next: the point the golden and lanes skills resume
  from after a restart or any stop. Reads only. Exit 0 printed; 2 usage.

.DESCRIPTION
  There is no progress file: the machine is the progress. One fleet per machine (build VM DESKCHECK-GUI-BUILD,
  lanes DESKCHECK-GUI-01.., the golden %ProgramData%\Deskcheck\golden\deskcheck-gui-golden.vhd).

  Prints one JSON object (schema deskcheck.fleet-state/2):
    {"schema", "group", "groups": [every [fleet.groups.*] table's name], "project_group": null|"<g>"|"" (the group
     whose golden record lists -ProjectRoot, any hash; "" the default group; when more than one does: the project's
     pinned [fleet] group among them, else -Group among them, else the default group, then the tables in file order;
     the facts file's fleet_groups ({root: g}) stands in for the runners' pins), "cores_per_vm": null|n (the group's table),
     "scaling": null|100|125|150 (the group's table: its lanes' display scaling),
     "regional_format": null|"<culture>" (the group's table: its lanes' regional format, canonical name),
     "display_language": null|"<tag>" (the group's table: its lanes' Windows display language, canonical tag),
     "language": {"asked", "wanted", "needs_pack", "in_golden", "pack_table", "pack_table_error", "differs", "ask"}
      (the group's display language against its golden, below),
     "rdp_probe": null|true|false (the group's table: its lanes have the desktop-over-RDP probe),
     "hyperv": "enabled"|"disabled"|"restart_pending"|"unavailable", "hyperv_admin": bool,
     "build_vm": null|{"name", "state"}, "golden": null|{"path", "projects": [{"root", "prerequisites_hash"}],
     "languages": [the Windows languages its record lists; none: a golden sealed before it listed them, en-US alone]},
     "this_project_in_golden": bool, "lanes": [{"name", "state", "golden_idle", "golden_idle_fault"}], "fleet": "none"|"setup"|"foreign",
     "machine_file": bool, "record": "absent"|"healthy"|"not_healthy"|"unreadable",
     "disk": {"path", "free_gb": null|n, "reserve_gb": n},
     "next": "hyperv"|"golden"|"lanes"|"first_vm_run"|"done",
     "details": {} | {"reason"} | {"differences": [{"engine"|"other", "recorded", "asked"} |
       {"engine"|"other", "changed", "recorded", "asked"} | {"changed": "ansi_code_page", "recorded", "asked"} |
       {"changed": "language_pack", "recorded": null, "asked"}]} |
       {"notice"}}
  hyperv_admin: this account's token holds Hyper-V Administrators (S-1-5-32-578); a membership added since the
  last sign-in does not count yet. golden is the golden VHD when it exists, with the projects of golden-projects.json
  (schema deskcheck.golden-projects/2, written by New-DeskcheckGolden.ps1; /1 still reads). this_project_in_golden:
  -ProjectRoot is one of them with the SHA-256 of its gui-tests\prerequisites.json (of no bytes when there is none),
  or, when the hash differs, with the same engines and other entries: a schema-2 file whose engine versions and
  clients, and other entries (name, version, and the setup hash of their installers and how), equal a /2 record's
  (trimmed text, ordinal) stays in the golden (a whitespace edit is no rebuild). Otherwise details.differences lists
  each as {engine, recorded, asked} (an engine; a blank version asked is ''), {engine, changed: "client", recorded,
  asked} ('<library> <version>' or null), {other, recorded, asked} (an other entry's version) or {other, changed:
  "how or installer", recorded, asked} (an other entry recorded without its setup hash counts as changed);
  recorded null is a new entry, or a schema-1 project's engine recorded before the golden read the versions it
  installed (null: the pinned default, version unknown; a newer record holds the pinned version itself). An engine
  or other entry the record holds and the file no longer names is {engine, changed: "dropped", recorded, asked: null}
  or {other, changed: "dropped", recorded, asked: null}; an engine Deskcheck does not install (a misspelling) is
  {engine, changed: "unknown engine", recorded: null, asked} (the golden refuses the file). A schema-1 file, whose
  versions are unknown, differs only by an engine or other entry the record lacks or no longer holds, an unknown
  engine, or another how or installer. A file database (sqlite) and an embedded one (mode embedded, firebird) have no server in the golden and are not compared. A /1 record holds no versions (no property), so only
  the hash speaks for it. A schema-1 file with a database in the golden gives details.notice "versions unknown,
  upgrade offered". The project's [app] ansi_code_page (its runner's config --resolved --json; deskcheck.toml, so the
  hash does not see it) is compared with the page the golden holds - the one ansi_code_page the group's records name
  (none: en-US, the same as 1252), whichever project's record names it - together with the other records' pages (the
  golden plan's own comparison, Compare-GoldenCodePage): a page that needs another system locale, or that clashes with
  another project's, is {changed: "ansi_code_page", recorded: <the held page>, asked} and the project is not in the
  golden (the golden phase then rebuilds or refuses with setup.code_page_clash); a
  runner that cannot be read compares nothing (the golden phase refuses on it). The facts file's ansi_code_pages
  ({root: n}) and runners_missing ([roots]) stand in for the runners.
  language: the group's Windows display language against its golden, decided here once (Compare-GoldenLanguage); the
  golden and lanes phases and their skills read it. asked: -DisplayLanguage, null for none. wanted: asked, else the
  group's display_language; null for none, and always for the default group. needs_pack: wanted, null for en-US.
  in_golden: no pack is needed, or golden-projects.json's languages lists it (a golden sealed before it listed them
  holds en-US alone). pack_table: the machine file's [fleet.language_packs.<needs_pack>], "present", "absent" or
  "unreadable" (pack_table_error says why); null when no pack is needed. differs: the group's finished lanes run
  another language than the asked one. ask: which skill asks the developer for the language, "golden" (before the
  group's first build begins) or "lanes"; null when it is asked, recorded, or finished lanes settle it. A golden that
  lacks the needed language, with a pack table or without, gives the difference {changed: "language_pack",
  recorded: null, asked: <tag>}, and the project is not in the golden; also for a project the golden does not hold yet.
  -NoRunner and -AnsiCodePage never start the project's runner (an elevated phase reads this state in its own process,
  and the runner is a file any unelevated process of the account can replace): -NoRunner compares no code page,
  -AnsiCodePage <n>|none compares that one; with either the project's pinned lane group is not known, so project_group
  goes on to -Group.
  fleet: foreign when golden-projects.json does not exist and the build VM, a lane, a [fleet] table in
  deskcheck.local.toml or a record does (a fleet built by hand, of any prefix, which this flow never changes);
  setup when this flow's files or VMs exist; none otherwise. record: the machine's one fleet readiness record as this
  group sees it: healthy only when its "groups" list names the group (no list: the default group alone), else absent. golden_idle: the lane has its golden-idle checkpoint
  (under any name a run accepts: golden-idle, -new or -old); without it the lane is unfinished (its clone stopped before
  the checkpoint) and the lanes phase removes it and clones it from scratch. When Hyper-V faults on the question the answer is unknown and reads
  true (no clone runs over a finished lane); golden_idle_fault then holds the fault text (else null).
  Invoke-DeskcheckNewLanes.ps1 reads it (such a lane is left out of the project's step). machine_file: deskcheck.local.toml has a [fleet] table. details.reason
  names why Hyper-V is unavailable: edition, cpu or nested. disk: the drive of the group's VMs (path, the root of
  %ProgramData%\Deskcheck\vms, or of <storage>\vms when the group's table sets one), where its build VM, golden
  and lanes go, and that drive's free space in whole GB, rounded down (free_gb; null when it could not be read), and what the lanes step keeps free there (reserve_gb: 40, or the
  group's disk_reserve_gb where Get-DeskcheckFleetCapacity.ps1 uses it). The
  golden skill compares it with what a first build and a first VM need, before the build.

  -DisplayLanguage without -Group is refused, setup.display_language_default_group (exit 1); one that is no specific
  culture is a usage error.

  -Group names a lane group; the fields above are that group's (its build VM DESKCHECK-BUILD-<G>, its lanes
  DESKCHECK-<G>-NN, its golden folder golden\<g>, under the table's storage folder when it sets one; a storage it
  refuses is setup.bad_storage, exit 1). A -Group with no [fleet.groups.<g>] table and no golden\<g> folder is
  refused, setup.no_group (exit 1) unless -NewGroup (the group is about to be made: the same rules then apply to a group
  with no table and no record). fleet foreign for a group: a VM with the group's prefix that is neither its build VM
  nor a lane 1..15, or a group setup did not create (no table, no record) whose prefix matches a VM.

  next: the first of hyperv (Hyper-V not enabled, or this account not in Hyper-V Administrators), golden (no
  golden, or this project not in it), lanes (no lane, or an unfinished one), first_vm_run (no healthy record), done. A foreign fleet
  gives done: the skills refuse on fleet.

  DESKCHECK_SETUP_FLEET_FACTS names a JSON of raw facts (the tests' seam; nothing is read from the machine then):
    {"hyperv_feature", "hyperv_reason", "group_member", "vms": [{"name", "state", "golden_idle"}], "golden_exists",
     "golden_projects_json", "machine_file", "record_text", "machine_text" (the machine file's text), "golden_folders"
     (names of the golden\<g> folders), "golden_projects_by_group" ({"<g>": json; "_default": the default group's}),
     "groups_skipped" ([{"group", "reason"}]: groups whose paths could not be read, so their golden was not looked for),
     "disk_free_gb" (absent: not known)}
  (golden_exists and golden_projects_json are -Group's own)
  (a VM without golden_idle there counts as having it).

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Get-DeskcheckFleetState.ps1 -ProjectRoot C:\work\my-app
#>
param(
    # The developer's project root; default the current folder.
    [string]$ProjectRoot = '',
    # The lane group to report on; '' is the default group (DESKCHECK-GUI-*).
    [string]$Group = '',
    # With -Group: the group is about to be made (Write of the golden phase); skip only the setup.no_group refusal.
    [switch]$NewGroup,
    # With -Group: the Windows display language asked for the group's lanes (the golden and lanes phases'
    # -DisplayLanguage), a language tag such as uk-UA, over the group's recorded display_language.
    [string]$DisplayLanguage = '',
    # Do not start the project's runner: its code page is not compared, its pinned lane group not known.
    [switch]$NoRunner,
    # The project's ANSI code page as the caller read it, a number or none; the runner is not started.
    [string]$AnsiCodePage = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')
. (Join-Path $PSScriptRoot 'lib\Prerequisites.ps1')

if (-not $ProjectRoot) { $ProjectRoot = (Get-Location).ProviderPath }
if (-not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) { Exit-Usage "-ProjectRoot is not a folder: $ProjectRoot" }
# As the elevated phases record it: a subst drive is the folder behind it (Invoke-DeskcheckElevated.ps1).
$ProjectRoot = (Get-RealPath (Resolve-Path -LiteralPath $ProjectRoot).ProviderPath).TrimEnd('\')
if (-not (Test-GroupName $Group)) { Exit-Usage "not a lane group name: '$Group'" }
$GivenPage = ConvertFrom-AnsiCodePageArgument $AnsiCodePage
if ($AnsiCodePage -and -not $GivenPage.valid) { Exit-Usage "-AnsiCodePage is a code page number or none: '$AnsiCodePage'" }
$askedLanguage = Get-AskedDisplayLanguageOrRefuse $DisplayLanguage $Group
$Paths = Get-FleetPathsOrRefuse $Group

# Hyper-V from what an unelevated account can read: the vmms service, the Microsoft-Hyper-V optional feature's
# InstallState (Win32_OptionalFeature: 1 enabled, 2 disabled; 0 = no such feature), the edition's SKU (98-101 are
# the Home editions, in every language) and virtualization. Enabled without vmms is Hyper-V waiting for its restart.
function ConvertTo-HyperVFact([bool]$Vmms, [int]$FeatureState, [int]$Sku, [bool]$Virtualization, [string]$Model) {
    if ($Vmms) { return @{ feature = 'enabled'; reason = $null } }
    if ($Sku -in 98, 99, 100, 101 -or $FeatureState -notin 1, 2) { return @{ feature = 'unavailable'; reason = 'edition' } }
    if ($FeatureState -eq 1) { return @{ feature = 'restart_pending'; reason = $null } }
    if (-not $Virtualization) {
        $reason = if ($Model -match 'Virtual') { 'nested' } else { 'cpu' }
        return @{ feature = 'unavailable'; reason = $reason }
    }
    @{ feature = 'disabled'; reason = $null }
}

function Get-HyperVFact {
    $feature = Get-CimInstance Win32_OptionalFeature -Filter "Name='Microsoft-Hyper-V'" -ErrorAction SilentlyContinue
    $cs = Get-CimInstance Win32_ComputerSystem
    $cpu = @(Get-CimInstance Win32_Processor)[0]
    ConvertTo-HyperVFact -Vmms ([bool](Get-Service -Name vmms -ErrorAction SilentlyContinue)) `
        -FeatureState $(if ($feature) { [int]$feature.InstallState } else { 0 }) -Sku ([int](Get-CimInstance Win32_OperatingSystem).OperatingSystemSKU) `
        -Virtualization ([bool]$cs.HypervisorPresent -or [bool]$cpu.VirtualizationFirmwareEnabled) -Model ([string]$cs.Model)
}

# The names a lane's golden-idle may carry: the fleet module's Get-GuiFleetCheckpointNames -Checkpoint 'golden-idle'
# (this script does not load the module; a test keeps the two the same). A re-take that stopped between its renames
# leaves only '-new' or '-old', and the next run renames it back.
$CheckpointNames = @('golden-idle', 'golden-idle-new', 'golden-idle-old')

function Get-MachineFacts {
    $hv = Get-HyperVFact
    $groups = [Security.Principal.WindowsIdentity]::GetCurrent().Groups | ForEach-Object { $_.Value }
    $vms = @()
    if ($hv.feature -eq 'enabled' -and (Get-Command Get-VM -ErrorAction SilentlyContinue)) {
        # Get-VM needs Hyper-V Administrators; without it no VM is seen, and next is hyperv anyway.
        $vms = @(Get-VM -ErrorAction SilentlyContinue | Where-Object { $_.Name -like 'DESKCHECK-*' } |
                ForEach-Object {
                    # The names a run accepts (the fleet module's Get-GuiFleetCheckpointNames; this script does not
                    # load the module): a lane a re-take left with only golden-idle-new or -old is finished, and the
                    # next run renames it back - no clone-gui-vm.ps1 over it.
                    # A Hyper-V fault is no "missing": golden_idle is then unknown ($null, which counts as having it, so
                    # no clone runs over a finished lane) and golden_idle_fault says why. Only "no such
                    # checkpoint" (ObjectNotFound, as the module's Test-GuiFleetHyperVNotFound reads it) means none.
                    $vmName = $_.Name
                    $present = $false
                    $fault = $null
                    foreach ($snapName in $CheckpointNames) {
                        try {
                            if (Get-VMSnapshot -VMName $vmName -Name $snapName -ErrorAction Stop) { $present = $true; break }
                        }
                        catch {
                            if ([string]$_.CategoryInfo.Category -eq 'ObjectNotFound' -and [string]$_.FullyQualifiedErrorId -like 'ObjectNotFound,*') { continue }
                            $fault = $_.Exception.Message
                            break
                        }
                    }
                    $goldenIdle = $present
                    if ($fault) { $goldenIdle = $null }
                    [pscustomobject]@{ name = $vmName; state = [string]$_.State; golden_idle = $goldenIdle; golden_idle_fault = $fault } })
    }
    $projectsJson = $null
    if (Test-Path -LiteralPath $Paths.golden_projects -PathType Leaf) { $projectsJson = [IO.File]::ReadAllText($Paths.golden_projects) }
    $machineText = if (Test-Path -LiteralPath $Paths.machine_file -PathType Leaf) { [IO.File]::ReadAllText($Paths.machine_file) } else { '' }
    $machineFile = $machineText -match '(?m)^\s*\[fleet\]\s*$'
    $root = Join-Path $Paths.machine_dir 'golden'
    $folders = @()
    $byGroup = [ordered]@{}
    $defaultRecord = Join-Path $root 'golden-projects.json'
    if (Test-Path -LiteralPath $defaultRecord -PathType Leaf) { $byGroup['_default'] = [IO.File]::ReadAllText($defaultRecord) }
    if (Test-Path -LiteralPath $root -PathType Container) {
        foreach ($d in @(Get-ChildItem -LiteralPath $root -Directory)) {
            if (-not (Test-GroupName $d.Name)) { continue }
            $folders += $d.Name
            $f = Join-Path $d.FullName 'golden-projects.json'
            if (Test-Path -LiteralPath $f -PathType Leaf) { $byGroup[$d.Name] = [IO.File]::ReadAllText($f) }
        }
    }
    # A group that keeps its golden in its table's storage has its folder there, not under the machine folder. A
    # group whose paths cannot be read (a refused storage) is skipped here and named in groups_skipped; that
    # group's own phase refuses it, naming the key.
    $skipped = @()
    foreach ($g in @(Get-FleetGroupNames $machineText | Where-Object { (Test-GroupName $_) -and $folders -notcontains $_ })) {
        try { $groupPaths = Get-FleetPaths $g }
        catch {
            $skipped += [ordered]@{ group = $g; reason = $_.Exception.Message }
            continue
        }
        if (-not (Test-Path -LiteralPath $groupPaths.golden_dir -PathType Container)) { continue }
        $folders += $g
        if (Test-Path -LiteralPath $groupPaths.golden_projects -PathType Leaf) { $byGroup[$g] = [IO.File]::ReadAllText($groupPaths.golden_projects) }
    }
    $record = $null
    $recordUnreadable = $false
    if (Test-Path -LiteralPath $Paths.record) {
        try { $record = [IO.File]::ReadAllText($Paths.record) } catch { $recordUnreadable = $true }
    }
    # The free space of the drive the group's VMs live on, in whole GB, rounded down (Get-DeskcheckFleetCapacity.ps1
    # reads the same counter and rounds to the nearest, so the two may differ by 1); a drive that does not answer is
    # not known, never 0.
    $freeGb = $null
    try {
        $drive = [IO.Path]::GetPathRoot($Paths.vm_store).TrimEnd('\')
        $disk = Get-CimInstance Win32_LogicalDisk -Filter ("DeviceID='" + $drive + "'") -ErrorAction Stop
        if ($disk -and $null -ne $disk.FreeSpace) { $freeGb = [long][Math]::Floor([long]$disk.FreeSpace / 1GB) }
    }
    catch { $freeGb = $null }
    [pscustomobject]@{
        disk_free_gb         = $freeGb
        hyperv_feature       = $hv.feature
        hyperv_reason        = $hv.reason
        group_member         = [bool]($groups -contains 'S-1-5-32-578')
        vms                  = $vms
        golden_exists        = (Test-Path -LiteralPath $Paths.golden -PathType Leaf)
        golden_projects_json = $projectsJson
        machine_file         = [bool]$machineFile
        record_text          = $record
        record_unreadable    = $recordUnreadable
        machine_text         = $machineText
        golden_folders       = $folders
        golden_projects_by_group = [pscustomobject]$byGroup
        groups_skipped       = $skipped
    }
}

function Get-RecordState($Facts) {
    if (Get-Property $Facts 'record_unreadable') { return 'unreadable' }
    $text = Get-Property $Facts 'record_text'
    if ($null -eq $text) { return 'absent' }
    try { $value = $text | ConvertFrom-Json } catch { return 'unreadable' }
    if ($value -isnot [pscustomobject]) { return 'unreadable' }
    if ((Get-Property $value 'healthy') -is [bool] -and $value.healthy) { 'healthy' } else { 'not_healthy' }
}

# Dot-sourced (the tests): the functions above only.
if ($MyInvocation.InvocationName -eq '.') { return }

$facts = if ($env:DESKCHECK_SETUP_FLEET_FACTS) {
    [IO.File]::ReadAllText($env:DESKCHECK_SETUP_FLEET_FACTS) | ConvertFrom-Json
}
else { Get-MachineFacts }

# The project's runner read once (its code page and its pinned lane group): a second question asks no runner again.
# With -AnsiCodePage or -NoRunner it is never started; status not_read is no answer, like a runner that cannot be read.
$script:ConfigRead = $null
function Get-ProjectConfigRead {
    if ($null -eq $script:ConfigRead) {
        if ($GivenPage.valid) { $script:ConfigRead = [pscustomobject]@{ status = 'ok'; code_page = $GivenPage.code_page; fleet_group = '' } }
        elseif ($NoRunner) { $script:ConfigRead = [pscustomobject]@{ status = 'not_read'; code_page = $null; fleet_group = '' } }
        else { $script:ConfigRead = Read-ProjectAnsiCodePage $ProjectRoot $(if ($env:DESKCHECK_SETUP_FLEET_FACTS) { $facts } else { $null }) }
    }
    $script:ConfigRead
}

$hyperv = [string](Get-Property $facts 'hyperv_feature')
$hypervAdmin = [bool](Get-Property $facts 'group_member')
# Hyper-V VM names are case-insensitive: deskcheck-gui-01 is a lane name as much as DESKCHECK-GUI-01.
$vms = @(Get-Property $facts 'vms' | Where-Object { $null -ne $_ -and ([string]$_.name).StartsWith('DESKCHECK-', [StringComparison]::OrdinalIgnoreCase) })
$machineText = [string](Get-Property $facts 'machine_text')
$groupNames = @(Get-FleetGroupNames $machineText | Where-Object { Test-GroupName $_ })
$hasTable = [bool]$Group -and ($groupNames -contains $Group)
$goldenFolders = @(Get-Property $facts 'golden_folders' | Where-Object { $_ })
if ($Group -and -not $NewGroup -and -not $hasTable -and -not ($goldenFolders -contains $Group)) {
    Exit-Refused 'setup.no_group' "no lane group '$Group': no [fleet.groups.$Group] table and no golden folder" ([ordered]@{ group = $Group })
}
$groupTable = Get-FleetGroupTable $machineText $Group
$cores = Get-TableCoresPerVm $groupTable
$scaling = Get-TableScaling $groupTable
$regionalFormat = Get-TableRegionalFormat $groupTable
$tableLanguage = Get-TableDisplayLanguage $groupTable
$rdpProbe = Get-TableRdpProbe $groupTable
$build =@($vms | Where-Object { $_.name -eq $Paths.build_vm })
$buildVm = if ($build.Count) { [ordered]@{ name = $build[0].name; state = [string]$build[0].state } } else { $null }
$lanes = @($vms | Where-Object { Test-LaneName $_.name $Group } | Sort-Object name |
        ForEach-Object { [ordered]@{ name = $_.name; state = [string]$_.state; golden_idle = Test-StateLaneFinished $_
                golden_idle_fault = Get-Property $_ 'golden_idle_fault' } })

$projectsJson = Get-Property $facts 'golden_projects_json'
$projects = @()
$recorded = @()
if ($projectsJson) {
    $parsed = ConvertTo-RealProjectRoots ($projectsJson | ConvertFrom-Json)
    $recorded = @(Get-Property $parsed 'projects' | Where-Object { $null -ne $_ })
    $projects = @($recorded | ForEach-Object { [ordered]@{ root = [string]$_.root; prerequisites_hash = [string]$_.prerequisites_hash } })
}
$golden = $null
$goldenLanguages = @()
if ($projectsJson) { $goldenLanguages = @(Get-Property $parsed 'languages' | Where-Object { $_ } | ForEach-Object { [string]$_ }) }
if (Get-Property $facts 'golden_exists') { $golden = [ordered]@{ path = $Paths.golden; projects = $projects; languages = $goldenLanguages } }
# A build has begun when the build VM or a golden is there; an unfinished lane is cloned again from scratch.
$finishedLanes = @(Get-StateFinishedLanes ([ordered]@{ lanes = $lanes }))
$language = Compare-GoldenLanguage $Group $askedLanguage ([string]$tableLanguage) ([bool]$golden) $goldenLanguages $machineText $finishedLanes.Count ([bool]$buildVm)
$hash = Get-PrerequisitesHash $ProjectRoot
$inGolden = $false
$differences = @()
$notice = $null
if ($golden) {
    $mine = @($recorded | Where-Object { ([string]$_.root).TrimEnd('\') -eq $ProjectRoot })
    $inGolden = [bool](@($mine | Where-Object { [string]$_.prerequisites_hash -eq $hash }).Count)
    # A changed file is not yet a changed golden: the engines and the other entries it asks are
    # compared with what a /2 record holds, as trimmed ordinal text. A /1 record (no "versions" property) holds none,
    # so only its hash can speak for it; a record's null version is the pinned default of a schema-1 project.
    $compared = $inGolden
    if ($mine.Count -and -not $inGolden) {
        $pre = Read-AppPrerequisites $ProjectRoot
        $rec = $mine[0]
        if ($pre.schema -in 1, 2 -and $rec.PSObject.Properties['versions']) {
            $held = [ordered]@{}
            $heldClient = @{}
            foreach ($v in @($rec.PSObject.Properties['versions'].Value | Where-Object { $null -ne $_ })) {
                $ver = Get-Property $v 'version'
                $held[[string]$v.engine] = $(if ($null -eq $ver) { $null } else { ([string]$ver).Trim() })
                $heldClient[[string]$v.engine] = Get-PrereqClientText (Get-Property $v 'client')
            }
            $heldOther = $null
            $heldSetup = @{}
            if ($rec.PSObject.Properties['other']) {
                $heldOther = [ordered]@{}
                foreach ($o in @($rec.PSObject.Properties['other'].Value | Where-Object { $null -ne $_ })) {
                    $ver = Get-Property $o 'version'
                    $heldOther[[string]$o.name] = $(if ($null -eq $ver) { $null } else { ([string]$ver).Trim() })
                    $heldSetup[[string]$o.name] = [string](Get-Property $o 'setup')
                }
            }
            foreach ($d in @($pre.databases)) {
                $engine = [string](Get-PrereqProp $d 'engine')
                if (-not $engine) { continue }
                if (($PrereqServerEngines + 'sqlite') -notcontains $engine) {
                    # A misspelled engine (postgres): the golden refuses it, and no later step installs it, so the
                    # project must not count as in the golden while its lanes run without the server.
                    $askedRaw = Get-PrereqProp $d 'version'
                    $asked = if ($null -ne $askedRaw) { ([string]$askedRaw).Trim() } else { $null }
                    $differences += [ordered]@{ engine = $engine; changed = 'unknown engine'; recorded = $null; asked = $asked }
                    continue
                }
                # A file database (sqlite) and an embedded one have no server in the golden: nothing of it is compared.
                if ($PrereqServerEngines -notcontains $engine -or (Test-PrereqEmbedded $d)) { continue }
                $was = if ($held.Contains($engine)) { $held[$engine] } else { $null }
                if ($pre.schema -eq 1) {
                    # Versions unknown: only an engine the golden does not hold is news.
                    if (-not $held.Contains($engine)) { $differences += [ordered]@{ engine = $engine; recorded = $null; asked = $null } }
                    continue
                }
                # A blank version is a difference too: the golden cannot hold it.
                $askedRaw = Get-PrereqProp $d 'version'
                $asked = if ($null -ne $askedRaw) { ([string]$askedRaw).Trim() } else { '' }
                if ($null -eq $was -or -not [string]::Equals($was, $asked, [StringComparison]::Ordinal)) {
                    $differences += [ordered]@{ engine = $engine; recorded = $was; asked = $asked }
                    continue
                }
                # The same server with another client: step 5 checks the client, so the golden runs again.
                $client = Get-PrereqClientText (Get-PrereqProp $d 'client')
                $wasClient = if ($heldClient.ContainsKey($engine)) { $heldClient[$engine] } else { $null }
                if (-not [string]::Equals($wasClient, $client, [StringComparison]::Ordinal)) {
                    $differences += [ordered]@{ engine = $engine; changed = 'client'; recorded = $wasClient; asked = $client }
                }
            }
            # An engine the golden holds for this project and its file no longer names: the project's own golden records
            # it without the engine (a kept project that names it no more is refused in another project's golden).
            $named = @($pre.databases | Where-Object { -not (Test-PrereqEmbedded $_) } | ForEach-Object { [string](Get-PrereqProp $_ 'engine') })
            foreach ($engine in @($held.Keys)) {
                if ($PrereqServerEngines -contains $engine -and $named -notcontains $engine) {
                    $differences += [ordered]@{ engine = $engine; changed = 'dropped'; recorded = $held[$engine]; asked = $null }
                }
            }
            if ($null -ne $heldOther) {
                foreach ($o in @($pre.other)) {
                    $name = [string](Get-PrereqProp $o 'name')
                    if (-not $name) { continue }
                    $askedRaw = Get-PrereqProp $o 'version'
                    $asked = if ($pre.schema -eq 2 -and $null -ne $askedRaw) { ([string]$askedRaw).Trim() } else { $null }
                    $was = if ($heldOther.Contains($name)) { $heldOther[$name] } else { $null }
                    $known = $heldOther.Contains($name)
                    if ($pre.schema -eq 1 -and -not $known) {
                        $differences += [ordered]@{ other = $name; recorded = $null; asked = $null }
                    }
                    elseif ($pre.schema -eq 2 -and (-not $known -or -not [string]::Equals([string]$was, [string]$asked, [StringComparison]::Ordinal) -or ($null -eq $was) -ne ($null -eq $asked))) {
                        $differences += [ordered]@{ other = $name; recorded = $was; asked = $asked }
                    }
                    elseif (-not [string]::Equals($heldSetup[$name], (Get-PrereqSetupHash $o), [StringComparison]::Ordinal)) {
                        # Same name and version, another command or installer (or one recorded before its hash was).
                        $differences += [ordered]@{ other = $name; changed = 'how or installer'; recorded = $was; asked = $asked }
                    }
                }
                # An other entry the golden recorded and the file no longer names: the software stays in the golden
                # (nothing uninstalls it), but the record no longer describes the file, so the project's golden
                # records it again.
                $namedOther = @($pre.other | ForEach-Object { [string](Get-PrereqProp $_ 'name') })
                foreach ($name in @($heldOther.Keys)) {
                    if ($namedOther -notcontains $name) {
                        $differences += [ordered]@{ other = $name; changed = 'dropped'; recorded = $heldOther[$name]; asked = $null }
                    }
                }
            }
            $inGolden = ($differences.Count -eq 0)
            $compared = $true
        }
    }
    # gui_user: the golden's file names the projects that made its console account an administrator (a file
    # written before it did names none, so their golden gave every project the standard user). A project that
    # asks another gui_user than its golden gave it needs the golden again, in both directions - also when its
    # record holds the file's own hash (a file that asked administrator before the golden made anyone one).
    # A /1 record whose hash differs is out of the golden anyway and names no difference. The difference reads
    # {"changed": "gui_user", "recorded": "standard"|"administrator", "asked": "standard"|"administrator"}.
    if ($mine.Count -and $compared) {
        $preUser = Read-AppPrerequisites $ProjectRoot
        # Schema 1 holds no gui_user, so it asks the standard user (a project gone back from 2 to 1 is one); a value
        # Get-PrereqGuiUser cannot read is no membership question: the golden refuses that file.
        if ($preUser.schema -in 1, 2 -and $null -eq (Get-PrereqGuiUserProblem $preUser)) {
            $admins = @(Get-Property $parsed 'gui_user_administrators' | Where-Object { $_ } | ForEach-Object { ([string]$_).TrimEnd('\') })
            $wasUser = if ($admins -contains $ProjectRoot) { 'administrator' } else { 'standard' }
            $askedUser = Get-PrereqGuiUser $preUser
            if (-not [string]::Equals($wasUser, $askedUser, [StringComparison]::Ordinal)) {
                $differences += [ordered]@{ changed = 'gui_user'; recorded = $wasUser; asked = $askedUser }
                $inGolden = $false
            }
        }
    }
    # The ANSI code page is in deskcheck.toml, not in prerequisites.json, so the hash never sees it: the
    # golden's system locale follows it. The project is in the golden only when the golden fits the pages its group now
    # asks - this project's page as read now and every other record's - by Compare-GoldenCodePage, the one answer the
    # golden plan uses too: the page the golden HOLDS comes from all the group's records, not from this
    # project's own record (a 1251 golden is no home for a project asking 1252, whatever its own record says). recorded
    # is the held page. A runner that cannot be read compares nothing here: the golden phase refuses on it.
    if ($mine.Count) {
        $read = Get-ProjectConfigRead
        if ($read.status -eq 'ok') {
            $fit = Compare-GoldenCodePage $recorded $ProjectRoot $read.code_page
            if (-not $fit.same) {
                $differences += [ordered]@{ changed = 'ansi_code_page'; recorded = $fit.held; asked = $read.code_page }
                $inGolden = $false
            }
        }
    }
    # The needed language is not in the golden: it is built again, with a pack table or without one (the golden phase
    # then asks for the table). Also for a project the golden does not hold yet.
    if (-not $language.in_golden) {
        $differences += [ordered]@{ changed = 'language_pack'; recorded = $null; asked = $language.needs_pack }
        $inGolden = $false
    }
    if ($inGolden -and $mine.Count) {
        $file = Read-AppPrerequisites $ProjectRoot
        $servers = @($file.databases | Where-Object { $PrereqServerEngines -contains [string](Get-PrereqProp $_ 'engine') -and -not (Test-PrereqEmbedded $_) })
        if ($file.schema -eq 1 -and $servers.Count) { $notice = 'versions unknown, upgrade offered' }
    }
}

# The group whose golden record lists this project (any hash). One golden only: that group. More than one (a project
# a developer also asked another group for, golden step 6): the group the project pins ([fleet] group of its
# deskcheck.toml, as its runner resolves it) when its golden lists the project, else -Group when its golden does, else
# the default group first, then the tables in file order.
$projectGroup = $null
$records = [ordered]@{}
$byGroup = Get-Property $facts 'golden_projects_by_group'
if ($byGroup) {
    foreach ($prop in $byGroup.PSObject.Properties) {
        $key = if ($prop.Name -eq '_default') { '' } else { $prop.Name }
        $records[$key] = $prop.Value
    }
}
if ($projectsJson) { $records[$Group] = $projectsJson }
$order = @($records.Keys | Sort-Object -Property @{ Expression = { $_ -ne '' } }, @{ Expression = { $groupNames.IndexOf($_) } })
$listing = @()
foreach ($name in $order) {
    try { $listed = @(Get-Property (ConvertTo-RealProjectRoots ($records[$name] | ConvertFrom-Json)) 'projects' | Where-Object { $null -ne $_ }) } catch { continue }
    if (@($listed | Where-Object { ([string]$_.root).TrimEnd('\') -eq $ProjectRoot }).Count) { $listing += $name }
}
if ($listing.Count -eq 1) { $projectGroup = $listing[0] }
elseif ($listing.Count -gt 1) {
    $configRead = Get-ProjectConfigRead
    $pin = if ($configRead.status -eq 'ok') { [string]$configRead.fleet_group } else { '' }
    $pinned = @(if ($pin) { $listing | Where-Object { [string]::Equals($_, $pin, [StringComparison]::OrdinalIgnoreCase) } })
    $asked = @($listing | Where-Object { [string]::Equals($_, $Group, [StringComparison]::OrdinalIgnoreCase) })
    $projectGroup = if ($pinned.Count) { $pinned[0] } elseif ($asked.Count) { $asked[0] } else { $listing[0] }
}

$record = Get-RecordState $facts
# One record serves the machine: a healthy one counts for this group only when it names it (a record without a
# "groups" list names the default group alone). Another group's first VM run is not this group's.
if ($record -eq 'healthy' -and (@(Get-RecordGroups ([string](Get-Property $facts 'record_text'))) -notcontains $Group)) { $record = 'absent' }
$machineFile = [bool](Get-Property $facts 'machine_file')
$fleet = 'none'
$strayVm = $false
if ($Group) {
    # A VM with this group's prefix (the table's vm_prefix, else DESKCHECK-<G>-) that is neither its build VM nor a lane
    # 1..15; a group setup did not create (no table, no record) takes any VM of the prefix.
    $prefix = if ($groupTable.Contains('vm_prefix') -and $groupTable['vm_prefix']) { [string]$groupTable['vm_prefix'] } else { $Paths.lane_prefix }
    foreach ($vm in $vms) {
        if (-not ([string]$vm.name).StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) -or $vm.name -eq $Paths.build_vm) { continue }
        $isLane = $false
        if (Test-LaneName $vm.name $Group) {
            # Compare the digits as text: a hand-built VM may carry any number of them.
            $digits = $vm.name.Substring($Paths.lane_prefix.Length).TrimStart('0')
            $isLane = ($digits.Length -ge 1 -and ($digits.Length -lt 3) -and [int]$digits -le $Paths.max_lanes)
        }
        if (-not $isLane -or (-not $hasTable -and -not $projectsJson)) { $strayVm = $true }
    }
    if ($strayVm -or (($buildVm -or $lanes.Count) -and -not $projectsJson)) { $fleet = 'foreign' }
    elseif ($buildVm -or $lanes.Count -or $projectsJson -or $golden) { $fleet = 'setup' }
}
elseif (($buildVm -or $lanes.Count -or $machineFile -or $record -ne 'absent') -and -not $projectsJson) { $fleet = 'foreign' }
elseif ($buildVm -or $lanes.Count -or $projectsJson -or $golden) { $fleet = 'setup' }

$next = if ($fleet -eq 'foreign') { 'done' }
elseif ($hyperv -ne 'enabled' -or -not $hypervAdmin) { 'hyperv' }
elseif (-not $inGolden) { 'golden' }
elseif (-not $lanes.Count -or @(Get-StateUnfinishedLanes ([ordered]@{ lanes = $lanes })).Count) { 'lanes' }
elseif ($record -ne 'healthy') { 'first_vm_run' }
else { 'done' }

$details = [ordered]@{}
$reason = Get-Property $facts 'hyperv_reason'
if ($hyperv -eq 'unavailable' -and $reason) { $details.reason = [string]$reason }
if ($differences.Count) { $details.differences = @($differences) }
if ($notice) { $details.notice = $notice }
# A group the scan could not look at is said, not left out without a word.
$skippedGroups = @(Get-Property $facts 'groups_skipped' | Where-Object { $null -ne $_ })
if ($skippedGroups.Count) { $details.skipped_groups = $skippedGroups }

$diskFree = Get-Property $facts 'disk_free_gb'
# The reserve the lanes step keeps free on that drive: Get-DeskcheckFleetCapacity.ps1's 40 GB, or the group's
# disk_reserve_gb where that script would use it.
$diskReserve = Get-FleetDiskReserveGbOfText $machineText $Group $Paths.machine_file
$disk = [ordered]@{
    path       = [IO.Path]::GetPathRoot($Paths.vm_store)
    free_gb    = $(if ($null -ne $diskFree) { [long]$diskFree } else { $null })
    reserve_gb = $(if ($null -ne $diskReserve) { [int]$diskReserve } else { 40 })
}

$out = [ordered]@{
    schema                 = 'deskcheck.fleet-state/2'
    group                  = $Group
    groups                 = $groupNames
    project_group          = $projectGroup
    cores_per_vm           = $cores
    scaling                = $scaling
    regional_format        = $regionalFormat
    display_language       = $tableLanguage
    language               = $language
    rdp_probe              = $rdpProbe
    hyperv                 = $hyperv
    hyperv_admin           = $hypervAdmin
    build_vm               = $buildVm
    golden                 = $golden
    this_project_in_golden = $inGolden
    lanes                  = $lanes
    fleet                  = $fleet
    machine_file           = $machineFile
    record                 = $record
    disk                   = $disk
    next                   = $next
    details                = $details
}
ConvertTo-AsciiJson (ConvertTo-Json -Compress -Depth 6 -InputObject $out)
exit 0
