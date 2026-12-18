<#
.SYNOPSIS
  A project's own step for its lanes: runs the project's gui-tests\fleet\new-lanes.ps1 on the lane
  group's finished lanes, unelevated. The script finds those lanes itself; -Lanes is for a hand run. -Mode Show
  says whether there is a hook and which lanes it would get; -Mode Write runs it. Exit 0 shown, no hook, no lane,
  or the hook exited 0; 1 the hook failed or the lanes could not be read; 2 usage.

.DESCRIPTION
  A lane is cloned from the golden and carries the project's state as the golden had it (an application database
  seed, for one). A project whose lanes need a step before their first run (a seed refresh) puts it in
  <project root>\gui-tests\fleet\new-lanes.ps1. The hook's contract:
    - it gets the lanes as ONE -Fleet string, comma-separated (DESKCHECK-APPS-02,DESKCHECK-APPS-03): -File binds
      it as one string, also to a [string[]] parameter, so the hook splits it on commas;
    - it runs in the project root, unelevated, after the lanes skill wrote the project's fleet wrapper
      (.deskcheck\deskcheck-fleet.ps1, which carries the project's lane group); it reaches the lanes through that
      wrapper or the fleet module, and holds each lane's lease while it works on it (Request-GuiFleetLease ...
      Remove-GuiFleetLease, as a run does, in the lease folder Get-DeskcheckFleetConfig names as LeaseDir), so a run
      never resets a lane under it; a lane another run holds is skipped and the hook exits non-zero naming it;
    - it is safe to run again: it skips a lane that already has its step (it gets every finished lane of the group,
      since nothing records which lanes an earlier run that stopped left without it);
    - it asks nothing: its standard input is closed;
    - it leaves each lane at its golden-idle checkpoint, taken again after a change it completed (only the hook knows
      whether its change completed, so Deskcheck never retakes it);
    - exit 0 is done; any other exit is a failure the lanes skill reports. A failure removes no lane: the lane is
      made and usable, its first run may be slower.

  The lanes: without -Lanes the script reads the group's lanes (-Group; '' the default group) with
  Get-DeskcheckFleetState.ps1, the same reader the lanes skill's step 1 runs, and takes each finished lane
  (Test-StateLaneFinished: golden_idle not false) whose golden_idle_fault is null. The others are in left_out as {name, why: "unfinished"}
  (its clone stopped before golden-idle) or {name, why: "not_read", fault} (Hyper-V faulted on the question). Hyper-V
  not enabled, or this account not in Hyper-V Administrators (no VM can be seen), or a state read that fails or
  refuses (setup.no_group, setup.bad_storage, ...) is refused with setup.new_lanes_failed (its details name the
  state's envelope), never read as "no lane". So is a group the lanes skill's step 1 would stop on: a hand-built
  fleet (state fleet foreign), or a group that is not the project's (state project_group is not -Group: a group
  whose golden lists the project - the pinned group or -Group when more than one golden lists it, else the default
  group first - read under -Group; the message names the project's group). A group with no lane at all is no lane: exit 0, nothing runs. With
  no hook nothing is read. -Lanes takes one comma-separated string
  instead (a hand run); each name is 1 to 63 letters, digits, '_', '.' or '-', a letter or digit first (anything else
  is usage, before anything runs); a name given twice, in any case, is passed once in its first spelling (VM names
  ignore case). -Lanes and -Group together are usage.

  Write runs powershell.exe -NoProfile -ExecutionPolicy Bypass -File <hook> -Fleet <lanes>, with the hook's output
  and errors in %LOCALAPPDATA%\Deskcheck\setup\logs\new-lanes-<yyyyMMdd-HHmmss-fff>.log (written when the hook
  ends). No lane to take: no hook runs (exit null, log null), exit 0. A failure of this script itself before the
  hook starts (no log folder, the hook not started) is refused on stderr with setup.new_lanes_failed and exit 1, with
  nothing on stdout. When the log cannot be written after the hook ran, the result still says the hook's exit, with
  log null and log_error saying why.

  -Mode Show prints (schema deskcheck.new-lanes/1) {"schema", "group", "hook": "<path>"|null, "lanes": [...],
  "left_out": [...]}. -Mode Write adds "exit": <hook's exit>|null and "log": "<path>"|null (null: no hook ran).

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Invoke-DeskcheckNewLanes.ps1 -ProjectRoot . -Group apps -Mode Show
#>
param(
    # The project whose gui-tests\fleet\new-lanes.ps1 runs.
    [string]$ProjectRoot = '',
    # The lane group whose finished lanes the hook gets; '' is the default group.
    [string]$Group = '',
    # A hand run: these lanes, comma-separated, instead of the group's.
    [string]$Lanes = '',
    # Show or Write.
    [string]$Mode = 'Show'
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

if ($Mode -notin @('Show', 'Write')) { Exit-Usage "-Mode is Show or Write: '$Mode'" }
if (-not $ProjectRoot -or -not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) {
    Exit-Usage "-ProjectRoot is not a folder: '$ProjectRoot'"
}
if (-not (Test-GroupName $Group)) { Exit-Usage "not a lane group name: '$Group'" }
$byHand = $PSBoundParameters.ContainsKey('Lanes')
if ($byHand -and $PSBoundParameters.ContainsKey('Group')) { Exit-Usage '-Lanes and -Group: one or the other' }
$root = (Resolve-Path -LiteralPath $ProjectRoot).ProviderPath
$names = @()
if ($byHand) {
    $seen = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    $names = @($Lanes -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ -and $seen.Add($_) })
    if (-not $names.Count) { Exit-Usage '-Lanes names no lane' }
    foreach ($n in $names) {
        if ($n -notmatch '\A[A-Za-z0-9][A-Za-z0-9_.-]{0,62}\z') { Exit-Usage "not a lane name: '$n'" }
    }
}

$hookPath = Join-Path $root 'gui-tests\fleet\new-lanes.ps1'
$hook = if (Test-Path -LiteralPath $hookPath -PathType Leaf) { $hookPath } else { $null }

function Write-Result($Object) { [Console]::Out.WriteLine((ConvertTo-AsciiJson (ConvertTo-Json -Compress -Depth 4 -InputObject $Object))) }

# The group's lanes, from the same reader the lanes skill's step 1 runs (in its own process: it ends with exit).
$leftOut = @()
if ($hook -and -not $byHand) {
    $details = [ordered]@{ group = $Group; hook = $hook }
    try {
        $psi = New-Object Diagnostics.ProcessStartInfo
        $psi.FileName = Join-Path $PSHOME 'powershell.exe'
        # The project root as '.' in its own folder: a quoted path ending in '\' (a drive root) would escape the quote,
        # and 'D:' without it is drive-relative.
        $psi.Arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $PSScriptRoot 'Get-DeskcheckFleetState.ps1') +
            '" -ProjectRoot .'
        $psi.WorkingDirectory = $root
        if ($Group) { $psi.Arguments += ' -Group "' + $Group + '"' }
        $psi.UseShellExecute = $false
        $psi.RedirectStandardInput = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $sp = [Diagnostics.Process]::Start($psi)
        $sp.StandardInput.Close()
        $stateErr = $sp.StandardError.ReadToEndAsync()
        $stateOut = $sp.StandardOutput.ReadToEnd()
        $sp.WaitForExit()
        $stateCode = $sp.ExitCode
        $stateErrText = $stateErr.Result
    }
    catch {
        Exit-Refused 'setup.new_lanes_failed' ('the lanes could not be read: ' + $_.Exception.Message) $details
    }
    if ($stateCode -ne 0) {
        $envelope = $null
        try { $envelope = ($stateErrText.Trim() -split "`r?`n")[-1] | ConvertFrom-Json } catch { $envelope = $null }
        $details['state'] = $envelope
        $why = if ($envelope -and (Get-Property $envelope 'message')) { "$($envelope.code): $($envelope.message)" } else { $stateErrText.Trim() }
        Exit-Refused 'setup.new_lanes_failed' ("the lanes could not be read: $why") $details
    }
    try { $state = $stateOut | ConvertFrom-Json } catch { $state = $null }
    # The property itself, not its value: an empty lanes array comes back from a function as nothing.
    if ($state -isnot [pscustomobject] -or -not $state.PSObject.Properties['lanes'] -or -not $state.PSObject.Properties['hyperv']) {
        Exit-Refused 'setup.new_lanes_failed' 'the lanes could not be read: the fleet state is not one JSON object with lanes' $details
    }
    # Without Hyper-V, or without Hyper-V Administrators, no VM can be seen: that is no answer, not "no lane".
    $admin = [bool](Get-Property $state 'hyperv_admin')
    if ([string]$state.hyperv -ne 'enabled' -or -not $admin) {
        $details['hyperv'] = [string]$state.hyperv
        $details['hyperv_admin'] = $admin
        Exit-Refused 'setup.new_lanes_failed' ("the lanes could not be read: Hyper-V is $($state.hyperv)" +
            $(if ($admin) { '' } else { ', and this account is not in Hyper-V Administrators' })) $details
    }
    # Where the lanes skill's step 1 stops, the hook does not run either: a hand-built fleet is never changed, and a
    # group whose golden does not list this project is another project's.
    $fleetKind = [string](Get-Property $state 'fleet')
    if ($fleetKind -eq 'foreign') {
        $details['fleet'] = $fleetKind
        Exit-Refused 'setup.new_lanes_failed' 'the lanes are a hand-built fleet (no golden this setup made lists them): the project''s step runs only on lanes /deskcheck:lanes made' $details
    }
    $projectGroup = Get-Property $state 'project_group'
    if ($null -eq $projectGroup -or [string]$projectGroup -ne $Group) {
        $details['project_group'] = $projectGroup
        $where = if ($null -eq $projectGroup) { 'no golden lists this project' }
        elseif ($projectGroup) { "this project's lanes are -Group $projectGroup" }
        else { "this project's lanes are the default group (no -Group)" }
        Exit-Refused 'setup.new_lanes_failed' ("this group is not the project's: $where") $details
    }
    foreach ($lane in @($state.lanes | Where-Object { $null -ne $_ })) {
        $fault = Get-Property $lane 'golden_idle_fault'
        if ($fault) { $leftOut += [ordered]@{ name = [string]$lane.name; why = 'not_read'; fault = [string]$fault } }
        elseif (-not (Test-StateLaneFinished $lane)) { $leftOut += [ordered]@{ name = [string]$lane.name; why = 'unfinished' } }
        else { $names += [string]$lane.name }
    }
}

$result = [ordered]@{ schema = 'deskcheck.new-lanes/1'; group = $Group; hook = $hook; lanes = $names; left_out = $leftOut }
if ($Mode -eq 'Show' -or -not $hook -or -not $names.Count) {
    if ($Mode -eq 'Write') { $result['exit'] = $null; $result['log'] = $null }
    Write-Result $result
    exit 0
}

try {
    if (-not $env:LOCALAPPDATA) { throw 'LOCALAPPDATA is not set: no folder for the log' }
    $logs = Join-Path $env:LOCALAPPDATA 'Deskcheck\setup\logs'
    New-Item -ItemType Directory -Force -Path $logs | Out-Null
    $log = Join-Path $logs ('new-lanes-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
    $fleet = $names -join ','

    $psi = New-Object Diagnostics.ProcessStartInfo
    $psi.FileName = Join-Path $PSHOME 'powershell.exe'
    $psi.Arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $hook + '" -Fleet ' + $fleet
    $psi.WorkingDirectory = $root
    $psi.UseShellExecute = $false
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $p = [Diagnostics.Process]::Start($psi)
}
catch {
    Exit-Refused 'setup.new_lanes_failed' ('the new-lanes hook could not be run: ' + $_.Exception.Message) ([ordered]@{ hook = $hook; lanes = $names })
}

# The hook runs from here on: whatever fails now, the result says the hook's exit once it ended.
$result['exit'] = $null
$result['log'] = $log
try {
    $p.StandardInput.Close()
    $err = $p.StandardError.ReadToEndAsync()
    $out = $p.StandardOutput.ReadToEnd()
    $p.WaitForExit()
    $result['exit'] = $p.ExitCode
    $text = "new-lanes: $hook -Fleet $fleet (in $root)`r`n" + $out
    if ($err.Result) { $text += "`r`n--- stderr ---`r`n" + $err.Result }
    $text += "`r`nexit $($p.ExitCode)`r`n"
    [IO.File]::WriteAllText($log, $text, (New-Object Text.UTF8Encoding $true))
}
catch {
    if (-not $p.HasExited) { $p.WaitForExit() }
    $result['exit'] = $p.ExitCode
    $result['log'] = $null
    $e = $_.Exception
    while ($e.InnerException) { $e = $e.InnerException }
    $result['log_error'] = $e.Message
}
Write-Result $result
if ($p.ExitCode -ne 0) { exit 1 }
exit 0
