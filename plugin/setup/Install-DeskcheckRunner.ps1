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
     "version": <runner version>|null, "fleet_wrapper": {"path", "renewal", "reason"}|null}
  "fleet_wrapper" is the project's .deskcheck\deskcheck-fleet.ps1, null where there is none or the source is a clone:
  Show says what Write will do with it. Write from a release has Install-DeskcheckFleetWrapper.ps1 -Mode Renew write a
  wrapper of an older setup again, so its gate goes with the runner; that script's text explains the words. A wrapper
  that was not renewed fails nothing here.
  -Mode Write empties .deskcheck\bin. From a release it copies the release's runner\ folder there (self-contained:
  it carries its own .NET runtime, so no SDK is needed). From a clone it runs, with the first dotnet that has a .NET
  SDK 9 or later
  (%LOCALAPPDATA%\Microsoft\dotnet first, then each on PATH) and DOTNET_ROOT set to its folder for the publish only,
    dotnet publish <clone>\src\Deskcheck.Cli -c Release -r win-x64 --self-contained true -o <ProjectRoot>\.deskcheck\bin
  The runner carries its own .NET 9 runtime: a framework-dependent apphost finds only the machine-wide dotnet's
  runtimes, and an SDK 10 alone, a user-local SDK or one in %USERPROFILE%\.dotnet leaves it none. It writes the
  build stamp, and prints the same object, status built.

  A release's runner replaces the project's by two renames: it is copied to .deskcheck\bin.next and checked (it must
  answer the release's version), the old .deskcheck\bin goes to .deskcheck\bin.previous, bin.next becomes bin. A
  refusal at any step puts back what it moved and leaves the old runner complete. The kept bin.previous of an earlier
  swap is set aside as bin.dropped first and deleted only after both renames succeeded; on a refusal it goes back.
  A bin.next left by an earlier end is replaced. Write prints "previous" too: the folder the previous runner lies in,
  or null.
  -Mode Restore renames the kept bin.previous in again (also when a call ended between the two renames and bin is
  missing); the runner it replaces goes through bin.dropped and is dropped. It needs no source and reads none, so a
  release that lost its files does not stop it (-DeskcheckRoot is not looked at). It prints
    {"schema", "runner": <path>, "version": <runner version>|null, "previous": null}
  A call that ended leaves a state the next Write or Restore repairs first: a bin.dropped is the one complete runner
  only when neither bin nor bin.previous is there (it becomes bin.previous); otherwise it is deleted.
  Every folder (bin, bin.next, bin.previous, bin.dropped) carries its own .gitignore with the line "*", so a git
  repository of the project, initialised or not, never lists one as untracked. A folder rename is tried again for
  about 2 seconds (a virus scanner may still read the copied exe), then refused.

  Refused: no source for Show or Write (setup.no_deskcheck_source); no SDK 9 for a clone, a .deskcheck\bin that cannot be emptied (a
  runner of it still running), a publish or copy that fails, or a runner that still does not answer the source's
  version after it (setup.build_failed, with the exit code and the last 20 output lines in details); with -Mode Write,
  a .deskcheck or .deskcheck\bin that is a link (setup.file_is_link: emptying it would empty the folder it leads to).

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
    # Show, Write or Restore.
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
    $git = @(Find-ProgramOnPath 'git')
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

# The folder the previous runner lies in, or $null.
function Get-PreviousPath {
    if (Test-Path -LiteralPath $previous -PathType Container) { $previous } else { $null }
}

# Write's object: Show's, with the previous runner's folder.
function Get-WrittenState($Source, [string]$Exe) {
    $state = Get-State $Source $Exe
    $state['previous'] = Get-PreviousPath
    $state
}

# The project's fleet wrapper, by the script that writes it: $WrapperMode is Show (looks only) or Renew.
function Get-FleetWrapper($Source, [string]$WrapperMode) {
    $path = Join-Path $ProjectRoot '.deskcheck\deskcheck-fleet.ps1'
    if ($Source.kind -ne 'release' -or -not (Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    $did = $null
    $reason = $null
    try {
        $said = & (Join-Path $PSScriptRoot 'Install-DeskcheckFleetWrapper.ps1') -ProjectRoot $ProjectRoot -DeskcheckRoot $Source.root -Mode $WrapperMode
        $doc = ($said | Select-Object -Last 1) | ConvertFrom-Json
        $did = [string]$doc.renewal
        if ($doc.PSObject.Properties['reason']) { $reason = $doc.reason }
    } catch { $did = 'failed'; $reason = $_.Exception.Message }
    if (-not $did) { $did = 'failed'; $reason = 'Install-DeskcheckFleetWrapper.ps1 printed no answer' }
    [ordered]@{ path = $path; renewal = $did; reason = $reason }
}

function Remove-Folder([string]$Path) {
    if (Test-Path -LiteralPath $Path) { Remove-Item -LiteralPath $Path -Recurse -Force -ErrorAction Stop }
}

# The one way a folder is renamed: tried again for about 2 seconds in 100 ms steps (a virus scanner may still read a
# file just copied), then the last error is thrown. [IO.Directory]::Move is all or nothing on one volume.
function Move-Folder([string]$From, [string]$To) {
    $until = [DateTime]::UtcNow.AddSeconds(2)
    while ($true) {
        try { [IO.Directory]::Move($From, $To); return }
        catch {
            if ([DateTime]::UtcNow -ge $until) { throw }
            Start-Sleep -Milliseconds 100
        }
    }
}

# The folder keeps itself out of the project's git repository, also where its .gitignore names .deskcheck/bin only.
function Add-GitIgnore([string]$Folder) {
    [IO.File]::WriteAllText((Join-Path $Folder '.gitignore'), "*`n")
}

# bin.next is deleted when a swap does not go on; a file a process holds may keep part of it, and the deletion has
# taken its .gitignore: written again.
function Remove-Next {
    try { Remove-Folder $next } catch { try { Add-GitIgnore $next } catch { } }
}

# A call that ended may have left bin.dropped. It is the one complete runner only with no bin and no bin.previous (it
# becomes bin.previous); beside either of them it is the runner a swap or a Restore was dropping, and is deleted.
function Repair-Folders {
    if (-not (Test-Path -LiteralPath $dropped)) { return }
    try {
        if (-not (Test-Path -LiteralPath $bin) -and -not (Test-Path -LiteralPath $previous)) { Move-Folder $dropped $previous }
        else { Remove-Folder $dropped }
    } catch {
        Exit-BuildFailed "$dropped, left by a call that ended, could not be repaired: $($_.Exception.Message)" $null @()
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
        }) + @(Find-ProgramOnPath 'dotnet')
    foreach ($dotnet in $candidates) {
        foreach ($line in (Invoke-Program $dotnet @('--list-sdks')).Lines) {
            if ($line -match '^(\d+)\.' -and [int]$Matches[1] -ge 9) { return $dotnet }
        }
    }
    $null
}

# --- usage --------------------------------------------------------------------------------------------------
if ($args.Count -gt 0) { Exit-Usage "unknown parameter or argument: $($args -join ' ')" }
$modes = @('Show', 'Write', 'Restore')
$Mode = @($modes | Where-Object { $_ -eq $Mode })[0]
if (-not $Mode) { Exit-Usage "unknown mode; the modes are $($modes -join ', ')" }
if (-not $ProjectRoot) { Exit-Usage '-ProjectRoot is missing: the project the runner is built into' }
if (-not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) { Exit-Usage "-ProjectRoot is not a folder: $ProjectRoot" }
$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).ProviderPath

$bin = Join-Path $ProjectRoot '.deskcheck\bin'
$exe = Join-Path $bin 'deskcheck.exe'
$next = Join-Path $ProjectRoot '.deskcheck\bin.next'
$previous = Join-Path $ProjectRoot '.deskcheck\bin.previous'
$dropped = Join-Path $ProjectRoot '.deskcheck\bin.dropped'

# Before the source is looked for: the way back must not need the release it leaves.
if ($Mode -eq 'Restore') {
    Repair-Folders
    if (-not (Test-Path -LiteralPath $previous -PathType Container)) { Exit-BuildFailed "there is no kept runner at $previous to put back" $null @() }
    $moved = $false
    try {
        if (Test-Path -LiteralPath $bin) { Add-GitIgnore $bin; Move-Folder $bin $dropped; $moved = $true }
        Move-Folder $previous $bin
    } catch {
        $why = $_.Exception.Message
        if ($moved -and -not (Test-Path -LiteralPath $bin)) { try { Move-Folder $dropped $bin } catch { $why += "; $bin could not be put back: $($_.Exception.Message)" } }
        Exit-BuildFailed "the kept runner could not be renamed to ${bin} (is a runner of it still running?): $why" $null @()
    }
    try { Remove-Folder $dropped } catch { }
    Write-State ([ordered]@{ schema = 'deskcheck.runner-install/1'; runner = $exe; version = (Get-RunnerVersion $exe); previous = (Get-PreviousPath) })
    exit 0
}

$source = Find-DeskcheckSource $DeskcheckRoot $ProjectRoot
$clone = $source.root

if ($Mode -eq 'Show') {
    $state = Get-State $source $exe
    $state['fleet_wrapper'] = Get-FleetWrapper $source 'Show'
    Write-State $state
    exit 0
}
Assert-NoLink $ProjectRoot @('.deskcheck/bin')

if ($source.kind -eq 'release') {
    # The release's runner is self-contained already: copied whole, after an empty bin (no file of an earlier build stays).
    # The source has its runner (Find-DeskcheckSource checks it); checked again here, before anything is renamed.
    if (-not (Test-ReleaseRunner $clone)) { Exit-BuildFailed "$clone has no runner\deskcheck.exe; the project's runner is kept" $null @() }
    Repair-Folders
    $commit = Get-ReleaseCommit $clone
    if (-not $commit) { $commit = $null }
    # Copied beside bin and checked there; bin is not touched until the copy answers the release's version.
    try {
        Remove-Folder $next
        New-Item -ItemType Directory -Force -Path $next | Out-Null
        # Literal paths: a release folder may hold [ or ], which -Path reads as a wildcard.
        Get-ChildItem -LiteralPath (Join-Path $clone 'runner') -Force -ErrorAction Stop |
            Copy-Item -Destination $next -Recurse -Force -ErrorAction Stop
        $stamp = [ordered]@{ schema = 'deskcheck.runner-build/2'; source_kind = 'release'; source_commit = $commit; source_release = $source.version; self_contained = $true }
        [IO.File]::WriteAllText((Join-Path $next $StampName), (ConvertTo-AsciiJson (ConvertTo-Json -InputObject $stamp)))
        Add-GitIgnore $next
    } catch {
        $why = $_.Exception.Message
        Remove-Next
        Exit-BuildFailed "the release's runner could not be copied from $clone\runner: $why" $null @()
    }
    if ((Get-State $source (Join-Path $next 'deskcheck.exe')).status -ne 'built') {
        Remove-Next
        Exit-BuildFailed "the runner copied from $clone does not answer version $($source.version)" $null @()
    }
    # The two renames. The kept runner of an earlier swap is set aside first and deleted only after both renames
    # succeeded; every failure puts back what was moved, in reverse.
    $hadBin = Test-Path -LiteralPath $bin
    $aside = $false
    $moved = $false
    try {
        if ($hadBin) {
            Add-GitIgnore $bin
            if (Test-Path -LiteralPath $previous) {
                try { Add-GitIgnore $previous } catch { }
                Move-Folder $previous $dropped
                $aside = $true
            }
            Move-Folder $bin $previous
            $moved = $true
        }
    } catch {
        $why = $_.Exception.Message
        if ($aside -and -not $moved) { try { Move-Folder $dropped $previous } catch { $why += "; the kept runner could not be put back: $($_.Exception.Message)" } }
        Remove-Next
        Exit-BuildFailed "$bin cannot be renamed (is a runner of it still running?): $why" $null @()
    }
    try { Move-Folder $next $bin }
    catch {
        $why = $_.Exception.Message
        $back = -not $moved
        if ($moved) { try { Move-Folder $previous $bin; $back = $true } catch { $why += "; the old runner could not be put back: $($_.Exception.Message)" } }
        if ($aside -and $back) { try { Move-Folder $dropped $previous } catch { $why += "; the kept runner could not be put back: $($_.Exception.Message)" } }
        Remove-Next
        Exit-BuildFailed "the copied runner could not be renamed to ${bin}: $why" $null @()
    }
    try { Remove-Folder $dropped } catch { }
    $state = Get-WrittenState $source $exe
    $state['fleet_wrapper'] = Get-FleetWrapper $source 'Renew'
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
# The lock file each project of the publish writes goes to its obj folder (NuGetLockFilePath, relative to the project):
# an SDK 9 restore drops net10.0 from Deskcheck.Licensing.Contract's tracked packages.lock.json, and the clone would
# show a change it did not make. The restore is not locked, as before.
$r = Invoke-Program $dotnet @('publish', (Join-Path $clone 'src\Deskcheck.Cli'), '-c', 'Release', '-r', 'win-x64', '--self-contained', 'true', '-p:NuGetLockFilePath=obj/runner-publish.packages.lock.json', '-o', $bin, '-nologo') @{ DOTNET_ROOT = $dotnetRoot }
if ($r.Code -ne 0) { Exit-BuildFailed "dotnet publish failed with exit code $($r.Code)" $r.Code $r.Lines }
$stamp = [ordered]@{ schema = 'deskcheck.runner-build/2'; source_kind = 'clone'; source_commit = $commit; source_release = $null; self_contained = $true }
[IO.File]::WriteAllText((Join-Path $bin $StampName), (ConvertTo-AsciiJson (ConvertTo-Json -InputObject $stamp)))
$state = Get-State $source $exe
if ($state.status -ne 'built') {
    Exit-BuildFailed "dotnet publish finished, but $exe does not answer version $($source.version)" $r.Code $r.Lines
}
$state['previous'] = $null
$state['fleet_wrapper'] = $null
Write-State $state
exit 0
