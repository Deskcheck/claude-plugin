<#
.SYNOPSIS
  Says which parts Deskcheck uses are on this machine, and installs the missing ones that can be installed, in the
  user's profile. Exit 0 shown or installed; 1 refused; 2 usage.

.DESCRIPTION
  Parts, in this order, each with its minimum. Every part is required but python, and but dotnet-sdk when setup takes
  Deskcheck from a release: Deskcheck without VMs and without the Journal runs no Python, so python is shown, and
  installed for those or on the developer's yes (the fleet's host rule and the Journal run in the plugin's hooks,
  which start python), and its absence never makes the status missing. The .NET SDK builds the runner from a
  Deskcheck clone only (a clone named
  with -DeskcheckRoot, or the clone this plugin lives in); a release's runner is prebuilt and self-contained.
    dotnet-sdk   9.0   a .NET SDK of major 9 or later in `dotnet --list-sdks` (a runtime alone is no SDK), of
                       %LOCALAPPDATA%\Microsoft\dotnet\dotnet.exe or of any dotnet on PATH
    python       3.11  `python --version` of the first python on PATH, the one the plugin's hooks run; when that is
                       the Windows Store alias (under %LOCALAPPDATA%\Microsoft\WindowsApps), Python is missing;
                       a Store install (a PythonSoftwareFoundation.Python.3.* folder beside the alias) is Python
    powershell   5.1   the Windows PowerShell this script runs in
    git          2.0   `git --version`

  -Mode Show prints one JSON object (schema deskcheck.prerequisites/1):
    {"schema", "status": "ready"|"missing", "parts": [{"name", "present", "version", "minimum", "install", "required"}]}
  version is what was found (null when nothing was), even below the minimum; install is how -Mode Install installs
  the part (dotnet-install or winget), or null when it cannot (python: no winget and no Python 3.11 or later here to
  take); required is false for python, and for dotnet-sdk with a release source. status is missing
  when a required part is not present.

  -Mode Install -Parts <names> installs each named part once, in the order given, and prints
  `installed <name> <version>` per part:
    dotnet-sdk   Microsoft's dotnet-install.ps1 -Channel 9.0 into %LOCALAPPDATA%\Microsoft\dotnet, which is then
                 added to the user's PATH (no user-wide DOTNET_ROOT). The script is downloaded from
                 https://dot.net/v1/dotnet-install.ps1 unless DESKCHECK_SETUP_DOTNET_INSTALL names a local copy.
    python       a Python 3.11 or later already here is taken: one on PATH behind the Store alias, or one in
                 %LOCALAPPDATA%\Programs\Python\Python3* (a per-user install whose "Add to PATH" was off). Else
                 winget install --id Python.Python.3.12 --source winget --scope user --silent --custom PrependPath=1
                 (the winget source only: a clean Windows' msstore source can fail its certificate check), and a winget
                 that fails is forgiven when it left one there ("already installed"). Its folder and Scripts go
                 first on the user's PATH (not a WindowsApps folder, which Windows keeps there itself). A new process puts the machine Path before the user Path: when python
                 there is still not 3.11 or later, Install refuses and names it (setup.path_shadowed).
  Nothing here needs an administrator. Refused: a part that is present or has no install (setup.cannot_install,
  before anything runs); an installer that fails, or a part still not found after it (setup.install_failed, with
  the exit code and the installer's last output lines in details); an older python first for a new process
  (setup.path_shadowed, with part, path and version in details).

  The user's PATH is written in HKCU\Environment as the registry holds it, unexpanded, keeping its value kind, and
  the change is broadcast (WM_SETTINGCHANGE), so a terminal started from Explorer afterwards sees it; a running
  Claude Code needs a restart. DESKCHECK_SETUP_USER_ENV_KEY and DESKCHECK_SETUP_MACHINE_ENV_KEY name keys under
  HKCU to use instead of the user's and the machine's environment (the tests' seam; nothing is broadcast then).

  Exit codes: 0 Show printed, or every part installed; 1 a refusal (the envelope {"code", "message", "details"} on
  stderr); 2 a usage error.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Get-DeskcheckPrerequisites.ps1 -Mode Show
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Get-DeskcheckPrerequisites.ps1 -Mode Install -Parts 'dotnet-sdk'
#>
param(
    # Show or Install.
    [string]$Mode = '',
    # The parts to install; one comma-separated string is split.
    [string[]]$Parts = @(),
    # The Deskcheck source setup uses (a clone or an unpacked release); only its kind matters here.
    [string]$DeskcheckRoot = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

$PartNames = @('dotnet-sdk', 'python', 'powershell', 'git')
$Minimum = @{ 'dotnet-sdk' = '9.0'; python = '3.11'; powershell = '5.1'; git = '2.0' }
$InstallKind = @{ 'dotnet-sdk' = 'dotnet-install'; python = 'winget'; powershell = $null; git = $null }
# Python runs only the plugin's hooks: the fleet's host rule and the Journal, both chosen later; never required.
$Optional = @('python')
# A release's runner is prebuilt: the SDK builds the runner from a clone only.
if ((Get-DeskcheckSourceKind $DeskcheckRoot) -eq 'release') { $Optional += 'dotnet-sdk' }

# The Windows Store alias of python: in a Microsoft\WindowsApps folder (any case), its python.exe opens the Store, it
# is not Python. A Python installed from the Store, or by the Python install manager, starts through an alias there
# too, with its package folder (PythonSoftwareFoundation.Python*) beside it: that one is Python, as the plugin's hooks
# and build\Invoke-Checks.ps1 take it (one rule in the three).
function Test-StoreAlias([string]$Path) {
    $dir = Split-Path -Parent $Path
    if ($dir -notmatch '\\Microsoft\\WindowsApps\\?$') { return $false }
    -not (Test-Path -Path (Join-Path ([WildcardPattern]::Escape($dir)) 'PythonSoftwareFoundation.Python*') -PathType Container)
}

# Every program of this name on PATH, in PATH order; for python, the Store alias left out. Other programs there
# (winget) are the real ones.
function Find-Program([string]$Name) {
    @(Get-Command $Name -CommandType Application -All -ErrorAction SilentlyContinue |
            Where-Object { $Name -ne 'python' -or -not (Test-StoreAlias $_.Source) } | ForEach-Object { $_.Source })
}

function Get-Version([string]$Text) {
    if ($Text -match '(\d+\.\d+(\.\d+)?)') { $Matches[1] } else { $null }
}

function Test-AtLeast([string]$Version, [string]$Min) {
    $Version -and ([version](Get-Version $Version)) -ge [version]$Min
}

# The dotnet a user-scope install puts in the profile first (a new folder on the user Path reaches no process
# started before it), then every dotnet on PATH: a machine-wide older SDK earlier on PATH hides no later one.
function Get-DotnetCandidates {
    $local = Join-Path $env:LOCALAPPDATA 'Microsoft\dotnet'
    @(foreach ($name in 'dotnet.exe', 'dotnet.cmd') {
            $p = Join-Path $local $name
            if (Test-Path -LiteralPath $p -PathType Leaf) { $p; break }
        }) + @(Find-Program 'dotnet')
}

function Find-DotnetSdk {
    $best = $null
    foreach ($dotnet in @(Get-DotnetCandidates)) {
        foreach ($line in (Invoke-Program $dotnet @('--list-sdks')).Lines) {
            $v = Get-Version $line
            if ($v -and (-not $best -or [version]$v -gt [version]$best)) { $best = $v }
        }
    }
    $best
}

function Get-PythonVersion([string]$Path) {
    $r = Invoke-Program $Path @('--version')
    if ($r.Code -ne 0) { return $null }
    Get-Version (@($r.Lines | Where-Object { $_ -match '^Python ' }) + '' | Select-Object -First 1)
}

# The python the plugin's hooks run: the first on PATH. The py launcher alone does not do, nor the Store alias.
function Find-Python {
    $first = @(Get-Command 'python' -CommandType Application -All -ErrorAction SilentlyContinue | ForEach-Object { $_.Source })
    if ($first.Count -eq 0 -or (Test-StoreAlias $first[0])) { return $null }
    Get-PythonVersion $first[0]
}

# A Python 3.11 or later already on this machine, as {Path, Version}: on PATH (behind the Store alias), then in
# the profile where per-user installs put it, newest first; or $null.
function Find-InstalledPython {
    $inProfile = @(Get-ChildItem -LiteralPath (Join-Path $env:LOCALAPPDATA 'Programs\Python') -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match '^Python3(\d+)$' } | Sort-Object { [int]($_.Name.Substring(7)) } -Descending |
            ForEach-Object {
                $dir = $_.FullName
                @(foreach ($name in 'python.exe', 'python.cmd') {
                        $p = Join-Path $dir $name
                        if (Test-Path -LiteralPath $p -PathType Leaf) { $p; break }
                    })
            })
    foreach ($p in @(Find-Program 'python') + $inProfile) {
        $v = Get-PythonVersion $p
        if (Test-AtLeast $v $Minimum['python']) { return [pscustomobject]@{ Path = $p; Version = $v } }
    }
    $null
}

function Find-Git {
    $found = @(Find-Program 'git')
    if ($found.Count -eq 0) { return $null }
    $r = Invoke-Program $found[0] @('--version')
    if ($r.Code -ne 0) { return $null }
    Get-Version (($r.Lines | Select-Object -First 1) + '')
}

function Find-Part([string]$Name) {
    switch ($Name) {
        'dotnet-sdk' { Find-DotnetSdk }
        'python' { Find-Python }
        'powershell' { '{0}.{1}.{2}' -f $PSVersionTable.PSVersion.Major, $PSVersionTable.PSVersion.Minor, [math]::Max(0, $PSVersionTable.PSVersion.Build) }
        'git' { Find-Git }
    }
}

function Get-Part([string]$Name) {
    $v = Find-Part $Name
    $install = $InstallKind[$Name]
    # Install takes a Python 3.11 that is here, else runs winget: with neither it could only refuse.
    if ($Name -eq 'python' -and @(Find-Program 'winget').Count -eq 0 -and -not (Find-InstalledPython)) { $install = $null }
    [ordered]@{
        name    = $Name
        present = [bool](Test-AtLeast $v $Minimum[$Name])
        version = $v
        minimum = $Minimum[$Name]
        install = $install
        required = $Optional -notcontains $Name
    }
}

# --- user-scope variables -----------------------------------------------------------------------------------
# The user's variables are HKCU\Environment, read and written as the registry holds them: the user Path is a
# REG_EXPAND_SZ whose %USERPROFILE% entries must stay unexpanded. DESKCHECK_SETUP_USER_ENV_KEY names another key
# under HKCU (the tests' seam).
function Open-UserEnvironment([bool]$Write) {
    $name = if ($env:DESKCHECK_SETUP_USER_ENV_KEY) { $env:DESKCHECK_SETUP_USER_ENV_KEY } else { 'Environment' }
    if ($Write) { [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($name) }
    else { [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($name) }
}

# The machine's variables, read only; DESKCHECK_SETUP_MACHINE_ENV_KEY names a key under HKCU instead.
function Open-MachineEnvironment {
    if ($env:DESKCHECK_SETUP_MACHINE_ENV_KEY) { return [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($env:DESKCHECK_SETUP_MACHINE_ENV_KEY) }
    [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SYSTEM\CurrentControlSet\Control\Session Manager\Environment')
}

function Get-PathEntries($Key) {
    if (-not $Key) { return @() }
    try { $value = [string]$Key.GetValue('Path', '', 'DoNotExpandEnvironmentNames') } finally { $Key.Dispose() }
    @($value -split ';' | Where-Object { $_.Trim() })
}

# Tells running programs (Explorer first) that the user's variables changed, so what they start next sees them.
function Send-EnvironmentChange {
    if ($env:DESKCHECK_SETUP_USER_ENV_KEY) { return }
    Add-Type -Namespace DeskcheckSetup -Name NativeMethods -MemberDefinition @'
[DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
public static extern IntPtr SendMessageTimeout(IntPtr hWnd, uint msg, UIntPtr wParam, string lParam, uint flags, uint timeout, out UIntPtr result);
'@
    $result = [UIntPtr]::Zero
    # HWND_BROADCAST, WM_SETTINGCHANGE, SMTO_ABORTIFHUNG, 5 s.
    [void][DeskcheckSetup.NativeMethods]::SendMessageTimeout([IntPtr]0xffff, 0x1A, [UIntPtr]::Zero, 'Environment', 2, 5000, [ref]$result)
}

function Add-UserPath([string[]]$Dirs) {
    $key = Open-UserEnvironment $true
    try {
        $has = $key.GetValueNames() -contains 'Path'
        $value = if ($has) { [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames') } else { '' }
        $kind = if ($has) { $key.GetValueKind('Path') } else { [Microsoft.Win32.RegistryValueKind]::ExpandString }
        $entries = @($value -split ';' | Where-Object { $_ })
        # An entry held unexpanded (%LOCALAPPDATA%\...) is the same folder as its expanded form.
        $have = @($entries | ForEach-Object { [Environment]::ExpandEnvironmentVariables($_).TrimEnd('\') })
        $add = @($Dirs | Where-Object { $have -notcontains $_.TrimEnd('\') })
        if ($add.Count -gt 0) { $key.SetValue('Path', ((@($add) + $entries) -join ';'), $kind) }
    }
    finally { $key.Dispose() }
    if ($add.Count -gt 0) { Send-EnvironmentChange }
}

# The program a process started from now on runs for $Name: its Path is the machine Path, then the user Path.
function Resolve-NewProcessProgram([string]$Name) {
    $entries = @(Get-PathEntries (Open-MachineEnvironment)) + @(Get-PathEntries (Open-UserEnvironment $false))
    $extensions = @($env:PATHEXT -split ';' | Where-Object { $_ })
    foreach ($entry in $entries) {
        $dir = [Environment]::ExpandEnvironmentVariables($entry).Trim().Trim('"')
        foreach ($ext in $extensions) {
            try { $p = Join-Path $dir ($Name + $ext) } catch { continue }
            if (Test-Path -LiteralPath $p -PathType Leaf) { return $p }
        }
    }
    $null
}

# --- installs -----------------------------------------------------------------------------------------------
function Exit-InstallFailed([string]$Part, [string]$Message, $Code, [string[]]$Lines) {
    $tail = @($Lines | Select-Object -Last 20)
    Write-Envelope 'setup.install_failed' $Message ([ordered]@{ part = $Part; exit_code = $Code; output = $tail })
    exit 1
}

function Install-DotnetSdk {
    $dir = Join-Path $env:LOCALAPPDATA 'Microsoft\dotnet'
    $script = $env:DESKCHECK_SETUP_DOTNET_INSTALL
    $downloaded = $null
    if (-not $script) {
        $script = Join-Path ([IO.Path]::GetTempPath()) ('dotnet-install-' + [guid]::NewGuid().ToString('N') + '.ps1')
        $downloaded = $script
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
            (New-Object Net.WebClient).DownloadFile('https://dot.net/v1/dotnet-install.ps1', $script)
        }
        catch {
            Remove-Item -LiteralPath $downloaded -Force -ErrorAction SilentlyContinue
            Exit-InstallFailed 'dotnet-sdk' "dotnet-install.ps1 could not be downloaded: $($_.Exception.Message)" $null @()
        }
    }
    try {
        $r = Invoke-Program (Join-Path $PSHOME 'powershell.exe') @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $script, '-Channel', '9.0', '-InstallDir', $dir)
    }
    finally {
        if ($downloaded) { Remove-Item -LiteralPath $downloaded -Force -ErrorAction SilentlyContinue }
    }
    if ($r.Code -ne 0) { Exit-InstallFailed 'dotnet-sdk' "dotnet-install.ps1 failed with exit code $($r.Code)" $r.Code $r.Lines }
    $v = Find-DotnetSdk
    if (-not (Test-AtLeast $v $Minimum['dotnet-sdk'])) {
        Exit-InstallFailed 'dotnet-sdk' "dotnet-install.ps1 finished, but no .NET SDK 9 is found in $dir" $r.Code $r.Lines
    }
    # No user-wide DOTNET_ROOT: it would point the developer's other .NET tools at a folder holding .NET 9 only.
    Add-UserPath @($dir)
    $v
}

function Install-Python {
    $found = Find-InstalledPython
    if (-not $found) {
        $winget = @(Find-Program 'winget')
        if ($winget.Count -eq 0) { Exit-InstallFailed 'python' 'winget is not on this machine; install Python 3.12 from python.org for the current user' $null @() }
        # --source winget: on a clean Windows the msstore source can fail its certificate check, and winget with no
        # source then asks which one to use instead of installing.
        $r = Invoke-Program $winget[0] @('install', '--id', 'Python.Python.3.12', '--source', 'winget', '--scope', 'user', '--silent', '--custom', 'PrependPath=1', '--accept-package-agreements', '--accept-source-agreements')
        # winget answers a package that is installed with no upgrade with an error: what it left counts.
        $found = Find-InstalledPython
        if (-not $found) {
            if ($r.Code -ne 0) { Exit-InstallFailed 'python' "winget failed with exit code $($r.Code)" $r.Code $r.Lines }
            Exit-InstallFailed 'python' 'winget finished, but no Python 3.11 or later is found; open a new terminal and run Show again' $r.Code $r.Lines
        }
    }
    # Its folder and Scripts go first on the user Path: PrependPath=1 asks the installer for the same, but a Python
    # installed before, or one behind the Store alias, may lack it. A Store-installed Python starts through
    # WindowsApps, which Windows keeps on the user Path itself and which holds no Scripts: nothing to add.
    $dir = Split-Path -Parent $found.Path
    if ($dir -notmatch '\\Microsoft\\WindowsApps\\?$') { Add-UserPath @($dir, (Join-Path $dir 'Scripts')) }
    $winner = Resolve-NewProcessProgram 'python'
    $winnerVersion = if ($winner -and -not (Test-StoreAlias $winner)) { Get-PythonVersion $winner } else { $null }
    if (-not (Test-AtLeast $winnerVersion $Minimum['python'])) {
        $what = if (-not $winner) { 'no python' } elseif ($winnerVersion) { "$winner (Python $winnerVersion)" } else { "$winner (the Windows Store alias)" }
        Write-Envelope 'setup.path_shadowed' "Python $($found.Version) is on the user Path, but a new process finds $what first on its Path; uninstall it, or upgrade it to 3.11 or later, then run Show again" ([ordered]@{ part = 'python'; path = $winner; version = $winnerVersion })
        exit 1
    }
    $found.Version
}

# --- usage --------------------------------------------------------------------------------------------------
if ($args.Count -gt 0) { Exit-Usage "unknown parameter or argument: $($args -join ' ')" }
$modes = @('Show', 'Install')
$Mode = @($modes | Where-Object { $_ -eq $Mode })[0]
if (-not $Mode) { Exit-Usage "-Mode is missing or unknown; the modes are $($modes -join ', ')" }
$Parts = @($Parts | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($Mode -eq 'Install' -and $Parts.Count -eq 0) { Exit-Usage "Install needs -Parts: any of $($PartNames -join ', ')" }
foreach ($p in $Parts) { if ($PartNames -notcontains $p) { Exit-Usage "unknown part: $p; the parts are $($PartNames -join ', ')" } }
# A part named twice is installed once (-notcontains ignores case, as the names do).
$unique = @()
foreach ($p in $Parts) { if ($unique -notcontains $p) { $unique += $p } }
$Parts = $unique

if ($Mode -eq 'Show') {
    $list = @(foreach ($n in $PartNames) { Get-Part $n })
    $missing = @($list | Where-Object { $_.required -and -not $_.present })
    $doc = [ordered]@{
        schema = 'deskcheck.prerequisites/1'
        status = if ($missing.Count -gt 0) { 'missing' } else { 'ready' }
        parts  = $list
    }
    [Console]::Out.Write((ConvertTo-AsciiJson (ConvertTo-Json -InputObject $doc -Depth 4)) + "`n")
    exit 0
}

# Install: every named part must be missing and installable before anything runs.
foreach ($n in $Parts) {
    $part = Get-Part $n
    if (-not $part.install) {
        Write-Envelope 'setup.cannot_install' "$n cannot be installed by this script; install it yourself, then run Show again" ([ordered]@{ part = $n })
        exit 1
    }
    if ($part.present) {
        Write-Envelope 'setup.cannot_install' "$n is already here ($($part.version)); nothing to install" ([ordered]@{ part = $n; version = $part.version })
        exit 1
    }
}
$installed = @()
foreach ($n in $Parts) {
    $v = if ($n -eq 'dotnet-sdk') { Install-DotnetSdk } else { Install-Python }
    [Console]::Error.Write("installed $n $v`n")
    $installed += [ordered]@{ name = $n; version = "$v" }
}
$doc = [ordered]@{ schema = 'deskcheck.prerequisites-install/1'; installed = $installed }
[Console]::Out.Write((ConvertTo-AsciiJson (ConvertTo-Json -InputObject $doc -Depth 4)) + "`n")
exit 0
