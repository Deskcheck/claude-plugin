<#
.SYNOPSIS
  Puts the Deskcheck runner into a project's .deskcheck\bin - copied from an installed release, or built from a
  Deskcheck clone - after saying whether it is already there. Exit 0 shown or built; 1 refused; 2 usage.

.DESCRIPTION
  The source is found as Find-DeskcheckSource finds it (lib\SetupCommon.ps1): -DeskcheckRoot (a clone or an
  unpacked release), else the clone this plugin comes from (Find-PluginClone) when -ProjectRoot lies inside it (Deskcheck's own development),
  else the installed release of the plugin's version (%LOCALAPPDATA%\Deskcheck\releases\<version>, which
  Install-DeskcheckRelease.ps1 writes), else that clone, said on stderr.

  The runner is <ProjectRoot>\.deskcheck\bin\deskcheck.exe (git-ignored by deskcheck init). It is built when it
  exists, `deskcheck --version` prints the source's version, and the build stamp beside it (deskcheck.build.json,
  schema deskcheck.runner-build/2; a /1 stamp reads as a clone's) names the same source: for a release, its
  source_release is the release's version and its source_commit the commit its marker names; for a clone, its source_commit is the clone's current commit.

  -Mode Show (the default) prints one JSON object (schema deskcheck.runner-install/1) and builds nothing:
    {"schema", "status": "built"|"build", "source": <folder>, "source_kind": "clone"|"release", "runner": <path>,
     "version": <runner version>|null}
  -Mode Write empties .deskcheck\bin. From a release it copies the release's runner\ folder there (self-contained:
  it carries its own .NET runtime, so no SDK is needed). From a clone it runs, with the first dotnet that has a .NET
  SDK 9 or later
  (%LOCALAPPDATA%\Microsoft\dotnet first, then each on PATH) and DOTNET_ROOT set to its folder for the publish only,
    dotnet publish <clone>\src\Deskcheck.Cli -c Release -r win-x64 --self-contained true -o <ProjectRoot>\.deskcheck\bin
  The runner carries its own .NET 9 runtime: a framework-dependent apphost finds only the machine-wide dotnet's
  runtimes, and an SDK 10 alone, a user-local SDK or one in %USERPROFILE%\.dotnet leaves it none. It writes the
  build stamp, and prints the same object, status built.

  Refused: no source (setup.no_deskcheck_source); no SDK 9 for a clone, a .deskcheck\bin that cannot be emptied (a
  runner of it still running), a publish or copy that fails, or a runner that still does not answer the source's
  version after it (setup.build_failed, with the exit code and the last 20 output lines in details).

  Exit codes: 0 Show printed, or Write built; 1 a refusal (the envelope {"code", "message", "details"} on stderr);
  2 a usage error.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Install-DeskcheckRunner.ps1 -ProjectRoot C:\work\my-app -Mode Write
#>
param(
    # The developer's project root.
    [string]$ProjectRoot = '',
    # The Deskcheck source, a clone or an unpacked release; default: as Find-DeskcheckSource (lib\SetupCommon.ps1) finds it.
    [string]$DeskcheckRoot = '',
    # Show or Write.
    [string]$Mode = 'Show'
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

$StampName = 'deskcheck.build.json'


function Get-RunnerVersion([string]$Exe) {
    if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) { return $null }
    try { $r = Invoke-Program $Exe @('--version') } catch { return $null }
    $line = @($r.Lines | Where-Object { $_ -match '^deskcheck ' })
    if ($r.Code -ne 0 -or $line.Count -eq 0) { return $null }
    ($line[0] -replace '^deskcheck\s+', '').Trim()
}

# The clone's commit, or $null where git cannot say (no git, or a copy that is no work tree).
function Get-CloneCommit([string]$Clone) {
    $git = @(Get-Command 'git' -CommandType Application -ErrorAction SilentlyContinue | ForEach-Object { $_.Source })
    if ($git.Count -eq 0) { return $null }
    try { $r = Invoke-Program $git[0] @('-C', $Clone, 'rev-parse', 'HEAD') } catch { return $null }
    if ($r.Code -ne 0 -or $r.Lines.Count -eq 0) { return $null }
    $r.Lines[0].Trim()
}

# The build stamp beside the runner names the source it came from: a clone's commit (one version number covers
# every build before a release, so the version alone cannot tell a runner built from an older commit), or a
# release's version. No stamp, or one that does not parse: $null. A /1 stamp is a clone's.
function Read-Stamp([string]$Bin) {
    $path = Join-Path $Bin $StampName
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    try { $doc = [IO.File]::ReadAllText($path) | ConvertFrom-Json } catch { return $null }
    $kind = if ($doc.PSObject.Properties['source_kind']) { [string]$doc.source_kind } else { 'clone' }
    [pscustomobject]@{
        kind    = $kind
        commit  = if ($doc.PSObject.Properties['source_commit']) { [string]$doc.source_commit } else { $null }
        release = if ($doc.PSObject.Properties['source_release']) { [string]$doc.source_release } else { $null }
    }
}

function Get-State($Source, [string]$Exe) {
    $v = Get-RunnerVersion $Exe
    $stamp = Read-Stamp (Split-Path -Parent $Exe)
    $current = [bool]($v -and $v -eq $Source.version -and $stamp -and $stamp.kind -eq $Source.kind)
    if ($current) {
        # A release by its version and its commit: every build before a release is one version.
        if ($Source.kind -eq 'release') { $current = $stamp.release -eq $Source.version -and [string]$stamp.commit -eq (Get-ReleaseCommit $Source.root) }
        else { $current = [bool]$stamp.commit -and $stamp.commit -eq [string](Get-CloneCommit $Source.root) }
    }
    [ordered]@{
        schema      = 'deskcheck.runner-install/1'
        status      = if ($current) { 'built' } else { 'build' }
        source      = $Source.root
        source_kind = $Source.kind
        runner      = $Exe
        version     = $v
    }
}

function Write-State($State) {
    [Console]::Out.Write((ConvertTo-AsciiJson (ConvertTo-Json -InputObject $State)) + "`n")
}

function Exit-BuildFailed([string]$Message, $Code, [string[]]$Lines) {
    Write-Envelope 'setup.build_failed' $Message ([ordered]@{ exit_code = $Code; output = @($Lines | Select-Object -Last 20) })
    exit 1
}

# The dotnet with a .NET SDK 9 or later: the user-local one first, then each on PATH (a machine-wide older SDK
# earlier on PATH does not hide a later one), or $null.
function Find-Dotnet9 {
    $local = Join-Path $env:LOCALAPPDATA 'Microsoft\dotnet'
    $candidates = @(foreach ($name in 'dotnet.exe', 'dotnet.cmd') {
            $p = Join-Path $local $name
            if (Test-Path -LiteralPath $p -PathType Leaf) { $p; break }
        }) + @(Get-Command 'dotnet' -CommandType Application -All -ErrorAction SilentlyContinue | ForEach-Object { $_.Source })
    foreach ($dotnet in $candidates) {
        foreach ($line in (Invoke-Program $dotnet @('--list-sdks')).Lines) {
            if ($line -match '^(\d+)\.' -and [int]$Matches[1] -ge 9) { return $dotnet }
        }
    }
    $null
}

# --- usage --------------------------------------------------------------------------------------------------
if ($args.Count -gt 0) { Exit-Usage "unknown parameter or argument: $($args -join ' ')" }
$modes = @('Show', 'Write')
$Mode = @($modes | Where-Object { $_ -eq $Mode })[0]
if (-not $Mode) { Exit-Usage "unknown mode; the modes are $($modes -join ', ')" }
if (-not $ProjectRoot) { Exit-Usage '-ProjectRoot is missing: the project the runner is built into' }
if (-not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) { Exit-Usage "-ProjectRoot is not a folder: $ProjectRoot" }
$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).ProviderPath

$source = Find-DeskcheckSource $DeskcheckRoot $ProjectRoot
$clone = $source.root
$bin = Join-Path $ProjectRoot '.deskcheck\bin'
$exe = Join-Path $bin 'deskcheck.exe'

if ($Mode -eq 'Show') {
    Write-State (Get-State $source $exe)
    exit 0
}

if ($source.kind -eq 'release') {
    # The release's runner is self-contained already: copied whole, after an empty bin (no file of an earlier build stays).
    # The source has its runner (Find-DeskcheckSource checks it); checked again here, before bin is emptied.
    if (-not (Test-ReleaseRunner $clone)) { Exit-BuildFailed "$clone has no runner\deskcheck.exe; the project's runner is kept" $null @() }
    if (Test-Path -LiteralPath $bin) {
        try { Remove-Item -LiteralPath $bin -Recurse -Force -ErrorAction Stop }
        catch { Exit-BuildFailed "$bin cannot be emptied (is a runner of it still running?): $($_.Exception.Message)" $null @() }
    }
    try {
        New-Item -ItemType Directory -Force -Path $bin | Out-Null
        # Literal paths: a release folder may hold [ or ], which -Path reads as a wildcard.
        Get-ChildItem -LiteralPath (Join-Path $clone 'runner') -Force -ErrorAction Stop |
            Copy-Item -Destination $bin -Recurse -Force -ErrorAction Stop
    } catch { Exit-BuildFailed "the release's runner could not be copied from $clone\runner: $($_.Exception.Message)" $null @() }
    $commit = Get-ReleaseCommit $clone
    if (-not $commit) { $commit = $null }
    $stamp = [ordered]@{ schema = 'deskcheck.runner-build/2'; source_kind = 'release'; source_commit = $commit; source_release = $source.version; self_contained = $true }
    [IO.File]::WriteAllText((Join-Path $bin $StampName), (ConvertTo-AsciiJson (ConvertTo-Json -InputObject $stamp)))
    $state = Get-State $source $exe
    if ($state.status -ne 'built') {
        Exit-BuildFailed "the runner copied from $clone does not answer version $($source.version)" $null @()
    }
    Write-State $state
    exit 0
}

$dotnet = Find-Dotnet9
if (-not $dotnet) { Exit-BuildFailed "no .NET SDK 9 or later, neither in %LOCALAPPDATA%\Microsoft\dotnet nor on PATH; a clone builds the runner with it: install it (Get-DeskcheckPrerequisites.ps1 -Mode Install -Parts dotnet-sdk -DeskcheckRoot `"$clone`")" $null @() }
# Self-contained: only the machine-wide dotnet's runtimes are where a framework-dependent apphost looks, and only
# when it has the .NET 9 ones. An empty bin first: a file of an earlier build (hostfxr.dll of a self-contained
# one, say) would be loaded by the new apphost.
$dotnetRoot = Split-Path -Parent $dotnet
if (Test-Path -LiteralPath $bin) {
    try { Remove-Item -LiteralPath $bin -Recurse -Force -ErrorAction Stop }
    catch { Exit-BuildFailed "$bin cannot be emptied (is a runner of it still running?): $($_.Exception.Message)" $null @() }
}
$commit = Get-CloneCommit $clone
$r = Invoke-Program $dotnet @('publish', (Join-Path $clone 'src\Deskcheck.Cli'), '-c', 'Release', '-r', 'win-x64', '--self-contained', 'true', '-o', $bin, '-nologo') @{ DOTNET_ROOT = $dotnetRoot }
if ($r.Code -ne 0) { Exit-BuildFailed "dotnet publish failed with exit code $($r.Code)" $r.Code $r.Lines }
$stamp = [ordered]@{ schema = 'deskcheck.runner-build/2'; source_kind = 'clone'; source_commit = $commit; source_release = $null; self_contained = $true }
[IO.File]::WriteAllText((Join-Path $bin $StampName), (ConvertTo-AsciiJson (ConvertTo-Json -InputObject $stamp)))
$state = Get-State $source $exe
if ($state.status -ne 'built') {
    Exit-BuildFailed "dotnet publish finished, but $exe does not answer version $($source.version)" $r.Code $r.Lines
}
Write-State $state
exit 0
