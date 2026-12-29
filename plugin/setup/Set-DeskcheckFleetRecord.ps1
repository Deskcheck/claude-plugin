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
  owner Administrators too, with rules of its own and none inherited (icacls /reset, /grant:r with the full control
  and read rules of record-rules.json beside this script, /inheritance:r): the folder's Modify for the fleet's
  account does not reach it. record-rules.json is the one source of the owner set, the owners trusted
  (Administrators, SYSTEM; the host rule's session start reads the same list) and the rules. A
  healthy record that already names the lane's group but still inherits rules, or lets another account than those
  with full control change or delete it, or has an owner not trusted (one written before those rules): given its own
  rules again, its text left as it is. A machine folder whose rules let an account other than Administrators and SYSTEM
  delete or rename it, or change its rules, or whose owner is another account (one set up before 0.1.5, where the
  fleet's account had Modify on the folder itself, or one it made): given the folder's rules again and Administrators
  as its owner (Initialize-MachineFolder), so the record cannot leave its path with its folder. A healthy record
  with its own rules that names the lane's group, in a folder with its rules: nothing to do.

  -Mode Show (unelevated) prints (schema deskcheck.record-plan/1)
    {"schema", "status": "write"|"done", "record", "lane", "group", "first_run"}
  "write" also for a healthy record that still needs its own rules, or whose folder needs its rules again (above).
  -Mode Write -ForUser -ResultPath -LogPath (elevated, Invoke-DeskcheckElevated.ps1 -Phase record) writes
    (schema deskcheck.phase-record/1) {"schema", "record", "owner", "folder_owner"}; each icacls call is checked
  (setup.record_owner names the one that failed).

  DESKCHECK_SETUP_PROGRAMDATA names another ProgramData (the tests' seam): the owner is neither set nor read there;
  the record's rules are.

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

# Who owns the record and which rules it has come from record-rules.json beside this script, the one source the host
# rule's session start reads too (TRUSTED): the owner set (Administrators), the owners trusted (Administrators,
# SYSTEM), full control (Administrators, SYSTEM) and read (Users).
# Read before the mode is checked, since the functions below need them: a file it cannot use is refused as every setup
# step refuses it (Get-FleetPathsOrRefuse), in the -ResultPath file too, where the elevated launcher reads it.
try { $Rules = Get-RecordRules }
catch {
    if ($MyInvocation.InvocationName -eq '.') { throw }
    if ($Mode -eq 'Write' -and $ResultPath) { $script:PhaseResultPath = $ResultPath }
    Exit-Refused 'setup.machine_file_unreadable' $_.Exception.Message
}
$Administrators = '*' + $Rules.owner
$TrustedOwners = @($Rules.trusted_owners)
# The record's own rules, none inherited. The machine folder's Modify for the fleet's account over what is in it
# (DELETE) must not reach the record, or that user - and the agent - could delete it.
$RecordRules = @('/grant:r') + @($Rules.full_control | ForEach-Object { "*${_}:(F)" }) + @($Rules.read | ForEach-Object { "*${_}:(RX)" })

# Each path's owner Administrators; a file's ACL reset (no rules of its own left), then given RecordRules with
# inheritance removed; every icacls call checked: the first that failed, as text, or nothing when all passed. A folder
# keeps its rules: the machine folder's are Initialize-MachineFolder's, and /reset would give it %ProgramData%'s again,
# where Users create. -NoOwner (the ProgramData seam): no /setowner, so a folder gets nothing.
function Set-RecordOwnerAndRules([string[]]$Paths, [string]$Icacls = (Join-Path ([Environment]::SystemDirectory) 'icacls.exe'), [switch]$NoOwner) {
    foreach ($path in $Paths) {
        $changes = @(@('/reset'), $RecordRules, @('/inheritance:r'))
        if (Test-Path -LiteralPath $path -PathType Container) { $changes = @() }
        if (-not $NoOwner) { $changes += , @('/setowner', $Administrators) }
        foreach ($change in $changes) {
            $global:LASTEXITCODE = 0
            & $Icacls $path @change | Out-Null
            if ($LASTEXITCODE) { return "icacls $path $($change -join ' ') ended with exit code $LASTEXITCODE" }
        }
    }
}

# The accounts RecordRules gives full control; any other account's rule that lets it write, delete, change the rules
# or take the owner (generic write and all too) means the record is not yet as Set-RecordOwnerAndRules leaves it.
$FullSids = @($Rules.full_control)
$Changing = [long]([Security.AccessControl.FileSystemRights]'WriteData, AppendData, WriteExtendedAttributes, WriteAttributes, Delete, ChangePermissions, TakeOwnership') -bor 0x50000000

# True when the record's ACL is not yet the one Set-RecordOwnerAndRules gives it: rules inherited, an allow rule that
# lets another account than those with full control change or delete it, or (without -NoOwner) an owner not in
# TrustedOwners (the owners the session start trusts: one it does not warn on is no record to fix either). A record
# written before those rules inherits the machine folder's Modify for the fleet's account.
function Test-RecordNeedsRules($Acl, [switch]$NoOwner) {
    if (-not $Acl.AreAccessRulesProtected) { return $true }
    if (-not $NoOwner -and $TrustedOwners -notcontains $Acl.GetOwner([Security.Principal.SecurityIdentifier]).Value) { return $true }
    foreach ($rule in @($Acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]))) {
        if ($rule.AccessControlType -ne 'Allow' -or $FullSids -contains $rule.IdentityReference.Value) { continue }
        if (([long]$rule.FileSystemRights -band $Changing) -ne 0) { return $true }
    }
    $false
}

# Show's answer: 'done' only for a healthy record (it names the lane's group) that has its own rules, in a machine folder
# that has its rules (Test-MachineFolderNeedsRules); 'write' otherwise, the record phase fixes what is missing.
function Get-RecordPlanStatus([bool]$Healthy, [bool]$NeedsRules, [bool]$FolderNeedsRules) {
    if ($Healthy -and -not $NeedsRules -and -not $FolderNeedsRules) { 'done' } else { 'write' }
}

# Dot-sourced (the tests): the functions above only.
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
$seam = [bool]$env:DESKCHECK_SETUP_PROGRAMDATA
# A machine folder whose rules let the fleet's account delete or rename it (set up before 0.1.5) gets them again; asked
# before Initialize-MachineFolder sets them. Not under the ProgramData seam, whose folder is the test account's.
$folderNeedsRules = $false
if (-not $seam -and (Test-Path -LiteralPath $paths.machine_dir -PathType Container)) {
    try { $folderNeedsRules = Test-MachineFolderNeedsRules (Get-PathAcl $paths.machine_dir) } catch { $folderNeedsRules = $true }
}
if ($Mode -eq 'Write') { Initialize-MachineFolder $paths $ForUser }
# The groups the record names now ('' the default group); the lane's group is added when it is not one of them.
$groups = @()
if (Test-Path -LiteralPath $paths.record -PathType Leaf) {
    try { $groups = @(Get-RecordGroups ([IO.File]::ReadAllText($paths.record))) } catch { $groups = @() }
}
$healthy = $groups -contains $passed.Group
# A healthy record written before it got rules of its own still needs them (an ACL that cannot be read: asked again)
$needsRules = $false
if ($healthy) {
    try { $needsRules = Test-RecordNeedsRules (Get-PathAcl $paths.record) -NoOwner:$seam } catch { $needsRules = $true }
}

if ($Mode -eq 'Show') {
    $status = Get-RecordPlanStatus $healthy $needsRules $folderNeedsRules
    $out = [ordered]@{ schema = 'deskcheck.record-plan/1'; status = $status; record = $paths.record; lane = $lane; group = $passed.Group; first_run = $FirstRun }
    ConvertTo-AsciiJson (ConvertTo-Json -Compress -InputObject $out)
    exit 0
}

$failed = $null
if (-not $healthy) {
    if (-not (Test-Path -LiteralPath $paths.machine_dir)) { New-Item -ItemType Directory -Force -Path $paths.machine_dir | Out-Null }
    [IO.File]::WriteAllText($paths.record, (ConvertTo-RecordText (@($groups) + @($passed.Group))), (New-Object Text.UTF8Encoding($false)))
    Write-Output "wrote $($paths.record) after the passed run in $lane"
    $failed = Set-RecordOwnerAndRules @($paths.machine_dir, $paths.record) -NoOwner:$seam
}
elseif ($needsRules) {
    # The icacls lines are the same for a record there already: its text is not written again
    $failed = Set-RecordOwnerAndRules @($paths.machine_dir, $paths.record) -NoOwner:$seam
    Write-Output "the record at $($paths.record) is there, healthy, and names this lane's group; it had no rules of its own (its folder's, or another owner's): gave it rules of its own"
}
elseif ($folderNeedsRules) {
    Write-Output "the record at $($paths.record) is there, healthy, and names this lane's group"
}
else { Write-Output "the record at $($paths.record) is there, healthy, and names this lane's group: nothing to do" }
# Whichever branch ran: Initialize-MachineFolder above gave the folder its rules and owner
if ($folderNeedsRules) {
    Write-Output "the machine folder $($paths.machine_dir) did not have its rules and owner (inherited rules, another owner, or an account that may delete, rename or change it, as set up before 0.1.5; or its rules could not be read): gave it its rules again and Administrators as its owner"
}
if ($failed) { Exit-Refused 'setup.record_owner' "the record's owner and rules could not be set: $failed" ([ordered]@{ log = $LogPath }) }

$owner = if ($seam) { 'not set (DESKCHECK_SETUP_PROGRAMDATA)' } else { Get-PathOwnerName $paths.record }
$folderOwner = if ($seam) { $owner } else { Get-PathOwnerName $paths.machine_dir }
Write-PhaseResult $ResultPath ([ordered]@{ schema = 'deskcheck.phase-record/1'; record = $paths.record; owner = $owner; folder_owner = $folderOwner })
Stop-Transcript | Out-Null
exit 0
