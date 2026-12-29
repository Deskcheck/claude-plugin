<#
.SYNOPSIS
  Runs one phase of the VM setup elevated, behind one UAC prompt, and prints what it did. Exit 0 the phase ran
  (its own exit code is in the output); 1 refused; 2 usage.

.DESCRIPTION
  The phases and their scripts, beside this one:
    hyperv   Enable-DeskcheckHyperV.ps1       Hyper-V, and the account into Hyper-V Administrators
    golden   New-DeskcheckGolden.ps1          the build VM and the golden image
    lanes    New-DeskcheckLanes.ps1           the lanes and the [fleet] table of the machine file
    record   Set-DeskcheckFleetRecord.ps1     the fleet readiness record

  Starts, through Process.Start with the runas verb (and waits for it),
    powershell -NoProfile -ExecutionPolicy Bypass -File <phase script> -Mode Write -ForUser <DOMAIN\user>
               -ResultPath <file> -LogPath <file> <the named arguments of -ArgumentsPath>
  -ArgumentsPath is a JSON object {"Name": value}: a string or number is passed as -Name value, true as the switch
  -Name, false not at all. A path among them (ProjectRoot, DeskcheckRoot, SourceVhd, FirstRun) is passed as a full
  path, a relative one read against the current folder: the elevated process starts in another folder, and sees no
  subst drive. The files are under %LOCALAPPDATA%\Deskcheck\setup\logs, <phase>-<yyyyMMdd-HHmmss>.log
  and .result.json; the phase writes its transcript to the log.

  The golden phase also gets -AnsiCodePage <n>|none, the project's ANSI code page: its ProjectRoot's runner
  (.deskcheck\bin\deskcheck.exe) is started here, before the prompt, and never in the elevated phase, because any
  unelevated process of the account can replace that file. Started from an administrator terminal, this script is
  elevated itself, and so is the runner it starts. The other phases start no runner. A golden run without a
  ProjectRoot folder in its arguments, or with an AnsiCodePage of its own there, is a usage error.

  Prints one JSON object (schema deskcheck.elevated-run/1):
    {"schema", "phase", "exit_code", "result", "log"}
  result is the JSON the phase wrote to its result file, or null; a phase that refused wrote its envelope there.

  Refused: the UAC prompt cancelled (setup.elevation_declined, nothing ran); golden, before the prompt: the project's
  runner is not there (setup.runner_missing) or cannot read its configuration (setup.config_unreadable).

  -Check runs nothing and prints {"schema": "deskcheck.elevation-check/1", "phase", "elevated", "prompt"}: elevated
  true when this process runs elevated already (Claude Code started from an administrator terminal), and then no UAC
  prompt shows (prompt false); a skill reads it before it says that a prompt comes. prompt is false also when the
  UAC policy elevates without asking (EnableLUA 0, or ConsentPromptBehaviorAdmin 0 for an account in
  Administrators); DESKCHECK_SETUP_UAC_POLICY is that policy's seam for the tests.

  DESKCHECK_SETUP_ELEVATE_VERB (the tests' seam): none starts the phase without RunAs; fail1223 and
  fail1223-method act as a cancelled prompt (the Win32Exception bare, and as a .NET method's error carries it);
  any other value is a usage error, never a real prompt.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Invoke-DeskcheckElevated.ps1 -Phase hyperv
#>
param(
    # hyperv, golden, lanes or record.
    [string]$Phase = '',
    # A JSON object of the phase's own named arguments.
    [string]$ArgumentsPath = '',
    # The account the phase works for; default this one.
    [string]$ForUser = '',
    # Say whether the phase will ask through a UAC prompt, and run nothing.
    [switch]$Check
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

$Scripts = [ordered]@{
    hyperv = 'Enable-DeskcheckHyperV.ps1'
    golden = 'New-DeskcheckGolden.ps1'
    lanes  = 'New-DeskcheckLanes.ps1'
    record = 'Set-DeskcheckFleetRecord.ps1'
}
if (-not $Scripts.Contains($Phase)) { Exit-Usage "-Phase is one of $(@($Scripts.Keys) -join ', '): '$Phase'" }
if ($ArgumentsPath -and -not (Test-Path -LiteralPath $ArgumentsPath -PathType Leaf)) { Exit-Usage "-ArgumentsPath is not a file: $ArgumentsPath" }

# This process's token is elevated already (Claude Code started from an administrator terminal): Windows shows no UAC
# prompt for the phase, so the skill must not announce one. DESKCHECK_SETUP_ASSUME_ELEVATED_AS is the tests' seam, as
# for Assert-ElevatedAs: an account = elevated, none = not.
$assumed = $env:DESKCHECK_SETUP_ASSUME_ELEVATED_AS
$elevatedAlready = if ($assumed) { $assumed -ne 'none' } else { [bool](Test-Elevated) }
if ($Check) {
    # A UAC policy can elevate without asking: EnableLUA 0 (UAC off), or ConsentPromptBehaviorAdmin 0 for an
    # account in Administrators (a filtered token holds that group as deny-only). A missing value is Windows' default,
    # which prompts. DESKCHECK_SETUP_UAC_POLICY is the tests' seam: 'EnableLUA=<n>;ConsentPromptBehaviorAdmin=<n>;
    # Administrators=<0|1>', a key left out = a missing value (not in Administrators).
    $policy = @{}
    if ($env:DESKCHECK_SETUP_UAC_POLICY) {
        foreach ($pair in $env:DESKCHECK_SETUP_UAC_POLICY -split ';') {
            if ($pair -match '^\s*(\w+)\s*=\s*(\d+)\s*$') { $policy[$Matches[1]] = [int]$Matches[2] }
        }
    }
    else {
        try {
            $key = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' -ErrorAction Stop
            foreach ($name in 'EnableLUA', 'ConsentPromptBehaviorAdmin') {
                if ($key.PSObject.Properties[$name]) { $policy[$name] = [int]$key.$name }
            }
        }
        catch { }
        if (@([Security.Principal.WindowsIdentity]::GetCurrent().Claims | Where-Object { $_.Value -eq 'S-1-5-32-544' }).Count) {
            $policy['Administrators'] = 1
        }
    }
    $silent = ($policy.ContainsKey('EnableLUA') -and $policy['EnableLUA'] -eq 0) -or
        ($policy.ContainsKey('ConsentPromptBehaviorAdmin') -and $policy['ConsentPromptBehaviorAdmin'] -eq 0 -and
        $policy.ContainsKey('Administrators') -and $policy['Administrators'] -eq 1)
    $answer = [ordered]@{ schema = 'deskcheck.elevation-check/1'; phase = $Phase; elevated = $elevatedAlready; prompt = -not ($elevatedAlready -or $silent) }
    ConvertTo-AsciiJson (ConvertTo-Json -Compress -InputObject $answer)
    exit 0
}
if (-not $ForUser) { $ForUser = [Security.Principal.WindowsIdentity]::GetCurrent().Name }

# One argument as the C runtime reads a command line: in quotes, a run of backslashes before a quote (and before
# the closing one) is doubled, so "C:\my proj\" keeps its last backslash and does not swallow what follows.
function ConvertTo-Argument([string]$Value) {
    if ($Value -ne '' -and $Value -notmatch '[\s"]') { return $Value }
    '"' + ([regex]::Replace($Value, '(\\*)("|$)', { param($m) $m.Groups[1].Value * 2 + $(if ($m.Groups[2].Value) { '\"' } else { '' }) })) + '"'
}

$named = $null
if ($ArgumentsPath) { $named = [IO.File]::ReadAllText($ArgumentsPath) | ConvertFrom-Json }
# The phases' arguments that name a file or a folder go on as full paths, made here, before the prompt: the elevated
# process starts in another folder, where a relative path names something else, and it sees no subst drive of this one.
# Every phase's path parameter belongs in this list. A path Windows cannot read stays as given: the phase refuses it.
if ($named) {
    foreach ($p in @($named.PSObject.Properties | Where-Object { $_.Name -in @('ProjectRoot', 'DeskcheckRoot', 'SourceVhd', 'FirstRun') })) {
        if ($p.Value -isnot [string] -or [string]::IsNullOrWhiteSpace($p.Value)) { continue }
        try { $p.Value = Get-RealPath ([IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath([string]$p.Value))) } catch { }
    }
}
# The golden phase needs the project's code page, which the project's own runner resolves: read here, before
# the prompt, with this process's own rights (an administrator terminal's are elevated).
$codePage = ''
if ($Phase -eq 'golden') {
    $root = [string](Get-Property $named 'ProjectRoot')
    if ([string]::IsNullOrWhiteSpace($root) -or -not (Test-Path -LiteralPath $root -PathType Container)) {
        Exit-Usage "-Phase golden needs ProjectRoot, the project's folder, in -ArgumentsPath: '$root'"
    }
    if ($named.PSObject.Properties['AnsiCodePage']) { Exit-Usage 'AnsiCodePage is not an argument to give: this script reads it from the project''s runner' }
    $root = $root.TrimEnd('\')
    $facts = if ($env:DESKCHECK_SETUP_FLEET_FACTS) { [IO.File]::ReadAllText($env:DESKCHECK_SETUP_FLEET_FACTS) | ConvertFrom-Json } else { $null }
    $read = Read-ProjectAnsiCodePage $root $facts
    if ($read.status -ne 'ok') { Exit-AnsiCodePageUnread $root $read }
    $codePage = if ($null -ne $read.code_page) { [string]$read.code_page } else { 'none' }
}

$logs = Join-Path $env:LOCALAPPDATA 'Deskcheck\setup\logs'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$log = Join-Path $logs "$Phase-$stamp.log"
$resultPath = Join-Path $logs "$Phase-$stamp.result.json"

$argv = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (ConvertTo-Argument (Join-Path $PSScriptRoot $Scripts[$Phase])),
    '-Mode', 'Write', '-ForUser', (ConvertTo-Argument $ForUser), '-ResultPath', (ConvertTo-Argument $resultPath),
    '-LogPath', (ConvertTo-Argument $log))
if ($codePage) { $argv += @('-AnsiCodePage', $codePage) }
if ($named) {
    foreach ($p in $named.PSObject.Properties) {
        if ($p.Value -is [bool]) {
            if ($p.Value) { $argv += "-$($p.Name)" }
        }
        # An empty or blank ProjectRoot or DeskcheckRoot names nothing: not passed on (the caller's folder goes along
        # below).
        elseif ($p.Name -in @('ProjectRoot', 'DeskcheckRoot') -and [string]::IsNullOrWhiteSpace([string]$p.Value)) { }
        elseif ($null -ne $p.Value) { $argv += @("-$($p.Name)", (ConvertTo-Argument ([string]$p.Value))) }
    }
}
# The hyperv and lanes phases take the Deskcheck source by the project's folder (Find-DeskcheckSource). An elevated
# process does not start in this one, so unless the arguments name the project or the source (a value, not null,
# empty or blank), this folder goes along.
$namesSource = $named -and @('ProjectRoot', 'DeskcheckRoot' | Where-Object {
        $named.PSObject.Properties[$_] -and -not [string]::IsNullOrWhiteSpace([string]$named.PSObject.Properties[$_].Value) }).Count -gt 0
if ($Phase -in @('hyperv', 'lanes') -and -not $namesSource) {
    # In the spelling of the folder: the elevated process sees no subst drive of this one.
    $argv += @('-ProjectRoot', (ConvertTo-Argument (Get-RealPath (Get-Location).ProviderPath)))
}

$verb = $env:DESKCHECK_SETUP_ELEVATE_VERB
if ($verb -and $verb -notin @('none', 'fail1223', 'fail1223-method')) {
    # A test seam this script does not know must never fall through to a real administrator prompt.
    Exit-Usage "DESKCHECK_SETUP_ELEVATE_VERB is none, fail1223 or fail1223-method, or unset: '$verb'"
}
# Process.Start, not Start-Process: Start-Process -Verb RunAs turns a cancelled prompt into an
# InvalidOperationException without its Win32Exception, and error 1223 is lost.
$psi = New-Object Diagnostics.ProcessStartInfo
$psi.FileName = Join-Path $PSHOME 'powershell.exe'
$psi.Arguments = $argv -join ' '
$psi.UseShellExecute = $true
if ($verb -eq 'none') { $psi.WindowStyle = [Diagnostics.ProcessWindowStyle]::Hidden } else { $psi.Verb = 'runas' }
try {
    if ($verb -eq 'fail1223') { throw (New-Object ComponentModel.Win32Exception 1223) }
    # As a .NET method's error reaches the script: a MethodInvocationException around the Win32Exception.
    if ($verb -eq 'fail1223-method') {
        throw (New-Object Management.Automation.MethodInvocationException('Exception calling "Start"', (New-Object ComponentModel.Win32Exception 1223)))
    }
    $process = [Diagnostics.Process]::Start($psi)
    $process.WaitForExit()
}
catch {
    for ($e = $_.Exception; $e; $e = $e.InnerException) {
        if ($e -is [ComponentModel.Win32Exception] -and $e.NativeErrorCode -eq 1223) {
            Write-Envelope 'setup.elevation_declined' "the administrator prompt for the $Phase phase was declined; nothing ran" ([ordered]@{ phase = $Phase })
            exit 1
        }
    }
    throw
}

$result = $null
if (Test-Path -LiteralPath $resultPath -PathType Leaf) { $result = [IO.File]::ReadAllText($resultPath) | ConvertFrom-Json }
$out = [ordered]@{
    schema    = 'deskcheck.elevated-run/1'
    phase     = $Phase
    exit_code = $process.ExitCode
    result    = $result
    log       = $log
}
ConvertTo-AsciiJson (ConvertTo-Json -Compress -Depth 8 -InputObject $out)
exit 0
