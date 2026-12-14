<#
.SYNOPSIS
  The record phase of the VM setup: the fleet readiness record, written only after the first case passed in a
  lane. From then on the plugin sends all GUI work of this machine to the VMs. -Mode Show says what it would do;
  -Mode Write does it, elevated. Exit 0 shown or done; 1 refused; 2 usage.

.DESCRIPTION
  -FirstRun is the gate's run record of that run, <worktree>\.deskcheck\runs\<run-id>.json (schema
  deskcheck.fleet-run/1). It counts only when its state is finished, its exit_code 0, its vm a lane of this flow
  (DESKCHECK-GUI-NN, or DESKCHECK-<G>-NN of a [fleet.groups.<g>] table), and every report.txt under its evidence folder says Result: PASSED (one at least). Anything
  else is refused, setup.first_run_not_passed: a failed VM run writes no record, and the desktop stays usable.

  Write: %ProgramData%\Deskcheck made if missing with the machine folder's own rules (Initialize-MachineFolder)
  and its owner Administrators (icacls /setowner *S-1-5-32-544), then fleet-readiness.json =
    {"schema": "deskcheck.fleet-readiness/0", "healthy": true}
  for the default group, or, once a named group's lane passed, with the lane groups whose first run passed:
    {"schema": "deskcheck.fleet-readiness/0", "healthy": true, "groups": ["", "fb5"]}
  ('' the default group; a record without "groups" names the default group alone). UTF-8, no byte-order mark,
  owner Administrators too. A healthy record that already names
  the lane's group: nothing to do.

  -Mode Show (unelevated) prints (schema deskcheck.record-plan/1)
    {"schema", "status": "write"|"done", "record", "lane", "group", "first_run"}
  -Mode Write -ForUser -ResultPath -LogPath (elevated, Invoke-DeskcheckElevated.ps1 -Phase record) writes
    (schema deskcheck.phase-record/1) {"schema", "record", "owner", "folder_owner"}; each icacls call is checked
  (setup.record_owner names the one that failed).

  DESKCHECK_SETUP_PROGRAMDATA names another ProgramData (the tests' seam): the owner is not set there.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Set-DeskcheckFleetRecord.ps1 -Mode Show -FirstRun C:\work\my-app\.deskcheck\runs\20261022-101500-ab12.json
#>
param(
    # Show or Write.
    [string]$Mode = 'Show',
    # The gate's run record of the first run in a lane.
    [string]$FirstRun = '',
    # Write: the account the phase works for.
    [string]$ForUser = '',
    # Write: where the result JSON goes.
    [string]$ResultPath = '',
    # Write: the transcript.
    [string]$LogPath = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

$Administrators = '*S-1-5-32-544'

# Each path's owner Administrators, a file's ACL reset first (it inherits the machine folder's rules), every icacls
# call checked: the first that failed, as text, or nothing when all passed. A folder keeps its rules: the machine
# folder's are Initialize-MachineFolder's, and /reset would give it %ProgramData%'s again, where Users create.
function Set-AdministratorsOwner([string[]]$Paths, [string]$Icacls = 'icacls.exe') {
    foreach ($path in $Paths) {
        $changes = @(@('/reset'), @('/setowner', $Administrators))
        if (Test-Path -LiteralPath $path -PathType Container) { $changes = @(, @('/setowner', $Administrators)) }
        foreach ($change in $changes) {
            $global:LASTEXITCODE = 0
            & $Icacls $path @change | Out-Null
            if ($LASTEXITCODE) { return "icacls $path $($change -join ' ') ended with exit code $LASTEXITCODE" }
        }
    }
}

# Dot-sourced (the tests): the function above only.
if ($MyInvocation.InvocationName -eq '.') { return }

if ($Mode -notin @('Show', 'Write')) { Exit-Usage "-Mode is Show or Write: '$Mode'" }
if ($Mode -eq 'Write') {
    if (-not $ForUser -or -not $ResultPath -or -not $LogPath) { Exit-Usage '-Mode Write needs -ForUser, -ResultPath and -LogPath' }
    $script:PhaseResultPath = $ResultPath
    Assert-ElevatedAs $ForUser
    Start-Transcript -LiteralPath $LogPath -Append | Out-Null
}

function Exit-NotPassed([string]$Why) {
    Exit-Refused 'setup.first_run_not_passed' "the record is written only after the first case passed in a lane: $Why" ([ordered]@{ first_run = $FirstRun })
}

# The lane the run passed in and its lane group ('' the default group), or a refusal.
function Get-PassedLane {
    if (-not $FirstRun) { Exit-NotPassed 'no -FirstRun (the gate''s run record, .deskcheck\runs\<run-id>.json)' }
    if (-not (Test-Path -LiteralPath $FirstRun -PathType Leaf)) { Exit-NotPassed "no run record at $FirstRun" }
    try { $run = [IO.File]::ReadAllText($FirstRun) | ConvertFrom-Json } catch { Exit-NotPassed "$FirstRun is not JSON" }
    if ((Get-Property $run 'state') -ne 'finished') { Exit-NotPassed "the run is $(Get-Property $run 'state'), not finished" }
    if ((Get-Property $run 'exit_code') -ne 0) { Exit-NotPassed "the run ended with exit code $(Get-Property $run 'exit_code')" }
    $vm = [string](Get-Property $run 'vm')
    $machineFile = (Get-FleetPathsOrRefuse).machine_file
    $machineText = if (Test-Path -LiteralPath $machineFile -PathType Leaf) { [IO.File]::ReadAllText($machineFile) } else { '' }
    $group = $null
    if (Test-LaneName $vm) { $group = '' }
    foreach ($g in @(Get-FleetGroupNames $machineText)) { if ((Test-GroupName $g) -and (Test-LaneName $vm $g)) { $group = $g } }
    if ($null -eq $group) { Exit-NotPassed "the run was not in a lane of this fleet (vm '$vm')" }
    $evidence = [string](Get-Property $run 'evidence')
    $worktree = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent (Resolve-Path -LiteralPath $FirstRun).ProviderPath))
    $dir = if ($evidence -and [IO.Path]::IsPathRooted($evidence)) { $evidence } elseif ($evidence) { Join-Path $worktree $evidence } else { '' }
    if (-not $dir -or -not (Test-Path -LiteralPath $dir -PathType Container)) { Exit-NotPassed "the run brought no evidence home ('$evidence')" }
    $reports = @(Get-ChildItem -LiteralPath $dir -Recurse -Filter 'report.txt' -File)
    if (-not $reports.Count) { Exit-NotPassed "no report.txt under $dir" }
    foreach ($r in $reports) {
        $reportText = [IO.File]::ReadAllText($r.FullName)
        if ($reportText -match '(?m)^Result: NOT FINISHED\s*$') { Exit-NotPassed "$($r.FullName) is a partial report (Result: NOT FINISHED): the run did not end" }
        if ($reportText -notmatch '(?m)^Result: PASSED\s*$') { Exit-NotPassed "$($r.FullName) does not say Result: PASSED" }
    }
    [pscustomobject]@{ Lane = $vm; Group = $group }
}

$passed = Get-PassedLane
$lane = $passed.Lane
$paths = Get-FleetPathsOrRefuse
if ($Mode -eq 'Write') { Initialize-MachineFolder $paths $ForUser }
# The groups the record names now ('' the default group); the lane's group is added when it is not one of them.
$groups = @()
if (Test-Path -LiteralPath $paths.record -PathType Leaf) {
    try { $groups = @(Get-RecordGroups ([IO.File]::ReadAllText($paths.record))) } catch { $groups = @() }
}
$healthy = $groups -contains $passed.Group

if ($Mode -eq 'Show') {
    $status = if ($healthy) { 'done' } else { 'write' }
    $out = [ordered]@{ schema = 'deskcheck.record-plan/1'; status = $status; record = $paths.record; lane = $lane; group = $passed.Group; first_run = $FirstRun }
    ConvertTo-AsciiJson (ConvertTo-Json -Compress -InputObject $out)
    exit 0
}

$seam = [bool]$env:DESKCHECK_SETUP_PROGRAMDATA
if (-not $healthy) {
    if (-not (Test-Path -LiteralPath $paths.machine_dir)) { New-Item -ItemType Directory -Force -Path $paths.machine_dir | Out-Null }
    [IO.File]::WriteAllText($paths.record, (ConvertTo-RecordText (@($groups) + @($passed.Group))), (New-Object Text.UTF8Encoding($false)))
    Write-Output "wrote $($paths.record) after the passed run in $lane"
    if (-not $seam) {
        $failed = Set-AdministratorsOwner @($paths.machine_dir, $paths.record)
        if ($failed) { Exit-Refused 'setup.record_owner' "Administrators could not be made the owner: $failed" ([ordered]@{ log = $LogPath }) }
    }
}
else { Write-Output "the record at $($paths.record) is there, healthy, and names this lane's group: nothing to do" }

$owner = if ($seam) { 'not set (DESKCHECK_SETUP_PROGRAMDATA)' } else { (Get-Acl -LiteralPath $paths.record).Owner }
$folderOwner = if ($seam) { $owner } else { (Get-Acl -LiteralPath $paths.machine_dir).Owner }
Write-PhaseResult $ResultPath ([ordered]@{ schema = 'deskcheck.phase-record/1'; record = $paths.record; owner = $owner; folder_owner = $folderOwner })
Stop-Transcript | Out-Null
exit 0
