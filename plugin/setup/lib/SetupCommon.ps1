# What the setup scripts share; each dot-sources this file. No script of its own: it defines functions, and first of all
# cleans this process's module path.

# In Windows PowerShell PowerShell 7's own module folders leave the PSModulePath of this process, and so of every process
# it starts. It says nothing: a script's output is read as JSON. A script's Join-Path before this may have loaded
# PowerShell 7's Microsoft.PowerShell.Management; its cmdlets work, and the other modules load from the cleaned path
# (measured 2026-12-26, pwsh 7.7.1). PowerShell 7 itself keeps its path.
. "$PSScriptRoot\ModulePath.ps1"
$null = Repair-ModulePath

# Whom a path in the machine folder may belong to: Get-RecordRules, Get-MachinePathDistrust.
. (Join-Path $PSScriptRoot 'MachinePathTrust.ps1')

function ConvertTo-AsciiJson([string]$Json) {
    # Every character outside ASCII as \uXXXX: the output reads the same in any console code page.
    [regex]::Replace($Json, '[^\x00-\x7F]', { param($m) '\u{0:x4}' -f [int][char]$m.Value })
}

# A refusal's envelope {"code", "message", "details"} on stderr.
# Depth 8, as Write-PhaseResult writes the same details: a capacity's previous.files sits five levels down.
function Write-Envelope([string]$Code, [string]$Message, $Details = $null) {
    $json = ConvertTo-Json -Compress -Depth 8 -InputObject ([ordered]@{ code = $Code; message = $Message; details = $Details })
    [Console]::Error.WriteLine((ConvertTo-AsciiJson $json))
}

function Exit-Usage([string]$Message) {
    Write-Envelope 'setup.usage' $Message
    exit 2
}

# A text as a PowerShell literal, and back. PowerShell ends a single-quoted literal at the four typographic single quotes
# too, so each of them is doubled as well. Up to 0.1.4 a script doubled ' alone: -Old reads what it wrote.
function ConvertTo-Literal([string]$Text) { "'" + ($Text -replace "['\u2018-\u201B]", '$0$0') + "'" }
function ConvertFrom-Literal([string]$Quoted, [switch]$Old) {
    $inner = $Quoted.Substring(1, $Quoted.Length - 2)
    if ($Old) { $inner -replace "''", "'" } else { $inner -replace "(['\u2018-\u201B])\1", '$1' }
}

# What a file is written to first, beside its target.
function Get-PartPath([string]$To) { $To + '.deskcheck-part' }

# The part an ended call left beside a file. One that cannot be deleted stops nothing: the next write there says why.
function Remove-PartFile([string]$To) {
    $part = Get-PartPath $To
    try { if (Test-Path -LiteralPath $part -PathType Leaf) { Remove-Item -LiteralPath $part -Force } } catch { }
}

# One rename over an existing file or to a new name, all or nothing: the .NET Framework has no call for both. 9 is
# MOVEFILE_REPLACE_EXISTING and MOVEFILE_WRITE_THROUGH. Tried again for about 2 seconds, as Install-DeskcheckRunner.ps1
# does (a virus scanner may still read a file just written); then the target is as it was, and the reason is thrown.
function Move-PartOver([string]$To) {
    if (-not ('DeskcheckSetup.FileRename' -as [type])) {
        Add-Type -Namespace DeskcheckSetup -Name FileRename -MemberDefinition @'
[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
public static extern bool MoveFileEx(string from, string to, uint flags);
'@
    }
    $part = Get-PartPath $To
    $until = [DateTime]::UtcNow.AddSeconds(2)
    while (-not [DeskcheckSetup.FileRename]::MoveFileEx($part, $To, 9)) {
        $why = New-Object ComponentModel.Win32Exception ([Runtime.InteropServices.Marshal]::GetLastWin32Error())
        if ([DateTime]::UtcNow -ge $until) { throw "$To could not be replaced: $($why.Message)." }
        Start-Sleep -Milliseconds 100
    }
}

# Writes a file so that it holds its old bytes or the new ones whenever the process ends. Its folder must be there.
function Write-WholeFile([string]$To, [byte[]]$Bytes) {
    if ($null -eq $Bytes) { $Bytes = New-Object byte[] 0 }
    try {
        $stream = New-Object IO.FileStream((Get-PartPath $To), [IO.FileMode]::Create, [IO.FileAccess]::Write, [IO.FileShare]::None)
        try { $stream.Write($Bytes, 0, $Bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
        Move-PartOver $To
    } catch {
        Remove-PartFile $To
        throw
    }
}

function Test-DeskcheckClone([string]$Dir) {
    (Test-Path -LiteralPath (Join-Path $Dir 'Deskcheck.sln') -PathType Leaf) -and
    (Test-Path -LiteralPath (Join-Path $Dir 'src\Deskcheck.Cli') -PathType Container)
}

# The version an unpacked release folder declares in its marker deskcheck-release.json, or $null (no marker, or one
# that does not parse or names no version). Schema deskcheck.release/2 adds "files" (Get-ReleaseFileHashes); /1, an
# older archive's, has none.
function Get-ReleaseVersion([string]$Dir) {
    $marker = Join-Path $Dir 'deskcheck-release.json'
    if (-not (Test-Path -LiteralPath $marker -PathType Leaf)) { return $null }
    try { $doc = [IO.File]::ReadAllText($marker) | ConvertFrom-Json } catch { return $null }
    if (-not $doc -or -not $doc.PSObject.Properties['version'] -or -not $doc.PSObject.Properties['schema']) { return $null }
    if (@('deskcheck.release/1', 'deskcheck.release/2') -notcontains $doc.schema) { return $null }
    [string]$doc.version
}

# The files a release marker lists (schema deskcheck.release/2, written by build\Build-Release.ps1): an ordered map of
# relative path with forward slashes -> lowercase SHA-256, every file of the archive but the marker. Empty for a /1
# marker, which lists none, and for a marker that does not parse. $null for a damaged /2 marker: one whose "files" is
# missing, is no object or lists no file (a /2 marker always lists the archive's files).
function Get-ReleaseFileHashes([string]$Dir) {
    $map = [ordered]@{}
    $marker = Join-Path $Dir 'deskcheck-release.json'
    if (-not (Test-Path -LiteralPath $marker -PathType Leaf)) { return $map }
    try { $doc = [IO.File]::ReadAllText($marker) | ConvertFrom-Json } catch { return $map }
    if (-not $doc) { return $map }
    $isV2 = $doc.PSObject.Properties['schema'] -and $doc.schema -eq 'deskcheck.release/2'
    $files = if ($doc.PSObject.Properties['files']) { $doc.files } else { $null }
    if ($files -isnot [pscustomobject]) {
        if ($isV2) { return $null }
        return $map
    }
    foreach ($p in $files.PSObject.Properties) { $map[$p.Name] = ([string]$p.Value).ToLowerInvariant() }
    if ($isV2 -and $map.Count -eq 0) { return $null }
    $map
}

# The commit a release marker names, or '' (no marker, none named, or one that does not parse). Every build before a
# release has one version, so only the commit tells two builds of it apart.
function Get-ReleaseCommitOf([string]$MarkerText) {
    try { $doc = $MarkerText | ConvertFrom-Json } catch { return '' }
    if (-not $doc -or -not $doc.PSObject.Properties['commit'] -or -not $doc.commit) { return '' }
    [string]$doc.commit
}
function Get-ReleaseCommit([string]$Dir) {
    $marker = Join-Path $Dir 'deskcheck-release.json'
    if (-not (Test-Path -LiteralPath $marker -PathType Leaf)) { return '' }
    try { $text = [IO.File]::ReadAllText($marker) } catch { return '' }
    Get-ReleaseCommitOf $text
}

function Test-DeskcheckRelease([string]$Dir) { [bool](Get-ReleaseVersion $Dir) }

# A release is its marker and its runner: one without runner\deskcheck.exe (a broken archive, a half copy) is none.
function Test-ReleaseRunner([string]$Dir) { Test-Path -LiteralPath (Join-Path $Dir 'runner\deskcheck.exe') -PathType Leaf }

# A lease on an installed release for as long as this process runs: <Root>\inuse\<pid>-<guid>.lock, held open with no
# sharing and deleted when it is closed (also when the process is killed). Install-DeskcheckRelease.ps1 refuses to
# replace a release with a held lease (setup.release_in_use). Only a folder that has inuse (an installed release; the
# installer makes it) gets one: no folder is created, so a release moved aside by an install is never made again. The
# open stream, or $null (a clone, no inuse folder, or the file could not be made). Keep it in a variable until exit.
function Enter-ReleaseLease([string]$Root) {
    if (-not $Root) { return $null }
    $folder = Join-Path $Root 'inuse'
    if (-not (Test-Path -LiteralPath $folder -PathType Container)) { return $null }
    try {
        New-Object IO.FileStream((Join-Path $folder ("$PID-" + [guid]::NewGuid().ToString('N') + '.lock')),
            [IO.FileMode]::CreateNew, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None, 1, [IO.FileOptions]::DeleteOnClose)
    } catch { $null }
}

# The plugin's own version (.claude-plugin\plugin.json of the plugin root, two folders above this lib folder), or $null.
function Get-PluginVersion {
    $json = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) '.claude-plugin\plugin.json'
    if (-not (Test-Path -LiteralPath $json -PathType Leaf)) { return $null }
    try { $doc = [IO.File]::ReadAllText($json) | ConvertFrom-Json } catch { return $null }
    if (-not $doc -or -not $doc.PSObject.Properties['version']) { return $null }
    [string]$doc.version
}

# Where installed releases live: DESKCHECK_RELEASES (the tests' seam), else %LOCALAPPDATA%\Deskcheck\releases.
function Get-ReleasesRoot {
    # $null when neither is set (a service account, a stripped environment): the callers refuse with an envelope.
    if ($env:DESKCHECK_RELEASES) { return $env:DESKCHECK_RELEASES }
    if (-not $env:LOCALAPPDATA) { return $null }
    Join-Path $env:LOCALAPPDATA 'Deskcheck\releases'
}

function Get-CloneVersionOf([string]$Clone) {
    try { $props = [xml][IO.File]::ReadAllText((Join-Path $Clone 'Directory.Build.props')) } catch { return $null }
    @($props.Project.PropertyGroup | ForEach-Object { if ($_.PSObject.Properties['Version']) { [string]$_.Version } } | Where-Object { $_ })[0]
}

# The drives subst made and the folders they stand for ('Z:' -> 'D:\Work'), read once per process from subst.exe.
function Get-SubstDrives {
    if (Get-Variable -Scope Script -Name SubstDrives -ErrorAction SilentlyContinue) { return $script:SubstDrives }
    $map = @{}
    try {
        $exe = Join-Path $env:SystemRoot 'System32\subst.exe'
        if ($env:SystemRoot -and (Test-Path -LiteralPath $exe -PathType Leaf)) {
            # A line is "Z:\: => D:\Work"; a drive of a UNC folder reads "Z:\: => UNC\host\share".
            foreach ($line in @(& $exe)) {
                if ([string]$line -match '^([A-Za-z]):\\: => (.+)$') {
                    # The letter is kept before the next -match, which sets $Matches anew.
                    $letter = $Matches[1].ToUpperInvariant()
                    $target = $Matches[2]
                    if ($target -match '^UNC\\(.+)$') { $target = '\\' + $Matches[1] }
                    $map[$letter + ':'] = $target
                }
            }
        }
    } catch { }
    $script:SubstDrives = $map
    $map
}

# A full path in the spelling of the folder it names: a subst drive becomes the folder it stands for, a UNC path to
# a share of this machine (\\localhost, \\127.0.0.1, \\<computer name>) the share's own folder. Any other path as it is.
function Get-RealPath([string]$Full) {
    for ($hops = 0; $hops -lt 8; $hops++) {
        $before = $Full
        if ($Full -match '^([A-Za-z]:)(\\.*)?$') {
            $subst = Get-SubstDrives
            $drive = $Matches[1].ToUpperInvariant()
            if ($subst.ContainsKey($drive)) { $Full = $subst[$drive].TrimEnd('\') + $(if ($Matches[2]) { $Matches[2] } else { '\' }) }
        } elseif ($Full -match '^\\\\([^\\]+)\\([^\\]+)(\\.*)?$') {
            $hostName = $Matches[1]; $share = $Matches[2]; $rest = $Matches[3]
            if (@('localhost', '127.0.0.1', '.', $env:COMPUTERNAME) -contains $hostName -and $share -notmatch '[''"]') {
                # One Win32_Share query per share and process: the clone walk asks for the same share at every level.
                if (-not (Get-Variable -Scope Script -Name ShareFolders -ErrorAction SilentlyContinue)) { $script:ShareFolders = @{} }
                $key = $share.ToUpperInvariant()
                if (-not $script:ShareFolders.ContainsKey($key)) {
                    try { $script:ShareFolders[$key] = [string]@(Get-CimInstance -ClassName Win32_Share -Filter "Name='$share'" -ErrorAction Stop)[0].Path } catch { $script:ShareFolders[$key] = '' }
                }
                $path = $script:ShareFolders[$key]
                if ($path -and $path -match '^[A-Za-z]:\\') { $Full = $path.TrimEnd('\') + $(if ($rest) { $rest } else { '\' }) }
            }
        }
        if ($Full -eq $before) { break }
    }
    $Full
}

# golden-projects.json as parsed, with every project's folder in the spelling Get-RealPath gives, so that one project is
# one project whether it was named by a subst drive or by the folder behind the drive. The caller's -ProjectRoot goes
# through Get-RealPath too. $Parsed itself is changed and returned.
function ConvertTo-RealProjectRoots($Parsed) {
    foreach ($p in @(Get-Property $Parsed 'projects' | Where-Object { $null -ne $_ -and $_.PSObject.Properties['root'] -and $_.root })) {
        $p.root = Get-RealPath ([string]$p.root)
    }
    if ($null -ne $Parsed -and $Parsed.PSObject.Properties['gui_user_administrators']) {
        $Parsed.gui_user_administrators = @($Parsed.gui_user_administrators | Where-Object { $_ } | ForEach-Object { Get-RealPath ([string]$_) })
    }
    $Parsed
}

# True when $Path is $Root or a folder below it: both made full paths (a relative one against the current folder) in the
# spelling of the folder they name (Get-RealPath: a subst drive, a UNC path to this machine), compared in any case,
# bounded by a backslash (C:\a\bc is not inside C:\a\b).
function Test-PathInside([string]$Path, [string]$Root) {
    if (-not $Path -or -not $Root) { return $false }
    $here = (Get-Location).ProviderPath
    try {
        $p = (Get-RealPath ([IO.Path]::GetFullPath($(if ([IO.Path]::IsPathRooted($Path)) { $Path } else { Join-Path $here $Path })))).TrimEnd('\')
        $r = (Get-RealPath ([IO.Path]::GetFullPath($(if ([IO.Path]::IsPathRooted($Root)) { $Root } else { Join-Path $here $Root })))).TrimEnd('\')
    } catch { return $false }
    $p.Equals($r, [StringComparison]::OrdinalIgnoreCase) -or $p.StartsWith($r + '\', [StringComparison]::OrdinalIgnoreCase)
}

# The repository folder git keeps for the checkout $Folder (its .git): $Folder\.git when that is a folder; for a worktree
# (.git a file, "gitdir: <folder>") the folder its gitdir's commondir names, else the folder above <main>\.git\worktrees\<n>.
# '' when $Folder has no .git or it cannot be read.
function Get-GitCommonDir([string]$Folder) {
    $git = Join-Path $Folder '.git'
    if (Test-Path -LiteralPath $git -PathType Container) { return [IO.Path]::GetFullPath($git) }
    if (-not (Test-Path -LiteralPath $git -PathType Leaf)) { return '' }
    try {
        $first = @([IO.File]::ReadAllLines($git))[0]
        if ([string]$first -notmatch '^gitdir:\s*(.+?)\s*$') { return '' }
        $gitdir = $Matches[1].Replace('/', '\')
        if (-not [IO.Path]::IsPathRooted($gitdir)) { $gitdir = Join-Path $Folder $gitdir }
        $gitdir = [IO.Path]::GetFullPath($gitdir)
        $common = Join-Path $gitdir 'commondir'
        if (Test-Path -LiteralPath $common -PathType Leaf) {
            $c = ([string]@([IO.File]::ReadAllLines($common))[0]).Trim().Replace('/', '\')
            if ($c) { return [IO.Path]::GetFullPath($(if ([IO.Path]::IsPathRooted($c)) { $c } else { Join-Path $gitdir $c })) }
        }
        $up = Split-Path -Parent $gitdir
        if ($up -and (Split-Path -Leaf $up) -eq 'worktrees') { return (Split-Path -Parent $up) }
        $gitdir
    } catch { '' }
}

# The git checkout root that holds $Path (the nearest folder at or above it with a .git) when it belongs to the
# repository of the checkout $Clone (the same Get-GitCommonDir: another worktree of it, or its main checkout when $Clone
# is a worktree, wherever its folder is), else ''.
function Find-WorktreeOfClone([string]$Path, [string]$Clone) {
    $walk = $Path
    while ($walk) {
        if (Test-Path -LiteralPath (Join-Path $walk '.git')) {
            $mine = Get-GitCommonDir $walk
            $theirs = Get-GitCommonDir $Clone
            if ($mine -and $theirs -and (Test-PathInside $mine $theirs) -and (Test-PathInside $theirs $mine)) { return $walk }
            return ''
        }
        $walk = Split-Path -Parent $walk
    }
    ''
}

# Said on stderr, once per process and line, when the clone setup takes its source from is not the plugin's version:
# the clone's Directory.Build.props moved on, or the plugin in Claude Code's cache is an older copy of it. A
# plugin in the cache (<plugins>\cache\<marketplace>\<plugin>\<version>) is told how to update itself.
function Write-CloneVersionWarning([string]$Clone, [string]$CloneVersion) {
    $plugin = Get-PluginVersion
    if (-not $plugin -or -not $CloneVersion -or $plugin -eq $CloneVersion) { return }
    $pluginDir = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
    $marketDir = if ($pluginDir) { Split-Path -Parent $pluginDir } else { '' }
    $cache = if ($marketDir) { Split-Path -Parent $marketDir } else { '' }
    $hint = if ($cache -and (Split-Path -Leaf $cache) -eq 'cache') {
        "update the plugin (claude plugin update $(Split-Path -Leaf $pluginDir)@$(Split-Path -Leaf $marketDir)) or check out version $plugin in the clone"
    } else { "check out version $plugin in the clone, or name another source with -DeskcheckRoot" }
    $line = "the clone $Clone is version $CloneVersion, the plugin is ${plugin}: setup takes Deskcheck $CloneVersion from the clone; $hint"
    if ((Get-Variable -Scope Script -Name SaidCloneVersion -ErrorAction SilentlyContinue) -and $script:SaidCloneVersion -eq $line) { return }
    [Console]::Error.WriteLine($line)
    $script:SaidCloneVersion = $line
}

# The clone this plugin comes from (Find-PluginClone) when the project ($ProjectRoot, '' = the current folder) lies inside it, else ''.
function Find-CloneForProject([string]$ProjectRoot = '') {
    $dir = Find-PluginClone
    if (-not $dir) { return '' }
    $project = if ($ProjectRoot) { $ProjectRoot } else { (Get-Location).ProviderPath }
    # The project in the spelling of its folder (a subst drive, a UNC path of this machine): the clone root found is
    # written into files (the fleet wrapper) and read by elevated phases, which see no subst drive.
    try { $full = Get-RealPath ([IO.Path]::GetFullPath($(if ([IO.Path]::IsPathRooted($project)) { $project } else { Join-Path (Get-Location).ProviderPath $project }))) } catch { return '' }
    if (-not (Test-PathInside $full $dir)) {
        # A git worktree of the clone's repository made outside the clone (git worktree add ..\wt) is that clone too.
        $tree = Find-WorktreeOfClone $full $dir
        if ($tree -and (Test-DeskcheckClone $tree)) { if ($tree.Length -gt 3) { return $tree.TrimEnd('\') } else { return $tree } }
        return ''
    }
    # The innermost clone that holds the project: a git worktree inside the clone (.claude\worktrees\<name>) is a
    # clone of its own, and its tree is the one being worked on, not the outer checkout.
    $walk = $full
    while ($walk -and (Test-PathInside $walk $dir)) {
        # A clone at a drive root keeps its backslash: D: alone is the current folder on D.
        if (Test-DeskcheckClone $walk) { if ($walk.Length -gt 3) { return $walk.TrimEnd('\') } else { return $walk } }
        $walk = Split-Path -Parent $walk
    }
    $dir
}

# The installed release of the plugin's version (<releases root>\<version>, its marker naming that version, with its
# runner), or $null.
# $Plugin and $Releases: the plugin's version and the releases root, when the caller has read them already.
function Find-InstalledRelease([string]$Plugin = (Get-PluginVersion), [string]$Releases = (Get-ReleasesRoot)) {
    if (-not $Plugin -or -not $Releases) { return $null }
    $candidate = Join-Path $Releases $Plugin
    if ((Test-Path -LiteralPath $candidate -PathType Container) -and (Get-ReleaseVersion $candidate) -eq $Plugin -and
        (Test-ReleaseRunner $candidate)) {
        return (Resolve-Path -LiteralPath $candidate).ProviderPath
    }
    $null
}

# Where the setup scripts take Deskcheck from: {kind = clone|release; root; version}. In this order:
#   1. -DeskcheckRoot: a clone (Deskcheck.sln + src\Deskcheck.Cli) or an unpacked release (deskcheck-release.json);
#   2. the clone this plugin comes from (Find-PluginClone), when the project ($ProjectRoot, '' = the current folder) lies inside it
#      (Deskcheck's own development: its samples, its own tree);
#   3. the installed release of the plugin's version: <releases root>\<version>, whose marker names that version;
#   4. that clone as a fallback, said on stderr (stdout carries the scripts' JSON).
# None: refused, setup.no_deskcheck_source (in an elevated phase's result file too). The fleet's files are at
# fleet\Deskcheck.Fleet in both kinds.
function Find-DeskcheckSource([string]$DeskcheckRoot, [string]$ProjectRoot = '') {
    if ($DeskcheckRoot) {
        if (Test-Path -LiteralPath $DeskcheckRoot -PathType Container) {
            $full = (Resolve-Path -LiteralPath $DeskcheckRoot).ProviderPath
            if (Test-DeskcheckClone $full) { return [pscustomobject]@{ kind = 'clone'; root = $full; version = (Get-CloneVersionOf $full) } }
            $v = Get-ReleaseVersion $full
            if ($v -and (Test-ReleaseRunner $full)) { return [pscustomobject]@{ kind = 'release'; root = $full; version = $v } }
        }
        Exit-Refused 'setup.no_deskcheck_source' "-DeskcheckRoot is neither a Deskcheck clone (Deskcheck.sln and src\Deskcheck.Cli) nor an unpacked release (deskcheck-release.json and runner\deskcheck.exe): $DeskcheckRoot" ([ordered]@{ deskcheck_root = $DeskcheckRoot })
    }
    $dir = Find-CloneForProject $ProjectRoot
    if ($dir) {
        $v = Get-CloneVersionOf $dir
        Write-CloneVersionWarning $dir $v
        return [pscustomobject]@{ kind = 'clone'; root = $dir; version = $v }
    }
    $plugin = Get-PluginVersion
    $releases = Get-ReleasesRoot
    $installed = Find-InstalledRelease $plugin $releases
    if ($installed) { return [pscustomobject]@{ kind = 'release'; root = $installed; version = $plugin } }
    $dir = Find-PluginClone
    if ($dir) {
        # Said once per process: a script may look for its source more than once (the golden phase does).
        $line = "no Deskcheck release $plugin installed under $releases; using the clone $dir"
        if (-not (Get-Variable -Scope Script -Name SaidCloneFallback -ErrorAction SilentlyContinue) -or $script:SaidCloneFallback -ne $line) {
            [Console]::Error.WriteLine($line)
            $script:SaidCloneFallback = $line
        }
        $v = Get-CloneVersionOf $dir
        Write-CloneVersionWarning $dir $v
        return [pscustomobject]@{ kind = 'clone'; root = $dir; version = $v }
    }
    Exit-Refused 'setup.no_deskcheck_source' "no Deskcheck release $plugin installed under $releases and no clone this plugin comes from; install it with Install-DeskcheckRelease.ps1 -Mode Write, or name a clone or an unpacked release with -DeskcheckRoot" ([ordered]@{ script = (Split-Path -Parent $PSScriptRoot); releases = $releases; version = $plugin })
}

# The kind of source setup will use, without refusing, by Find-DeskcheckSource's order: 'clone' for a -DeskcheckRoot
# clone, the clone this plugin comes from with the project inside it, or that clone as the fallback when no release of the
# plugin's version is installed; else 'release' (an unpacked release named, one installed, or one setup installs
# before it needs it).
function Get-DeskcheckSourceKind([string]$DeskcheckRoot, [string]$ProjectRoot = '') {
    if ($DeskcheckRoot) {
        if ((Test-Path -LiteralPath $DeskcheckRoot -PathType Container) -and (Test-DeskcheckClone $DeskcheckRoot)) { return 'clone' }
        return 'release'
    }
    if (Find-CloneForProject $ProjectRoot) { return 'clone' }
    if (Find-InstalledRelease) { return 'release' }
    if (Find-PluginClone) { 'clone' } else { 'release' }
}

# The Deskcheck clone this plugin comes from (Deskcheck's own development, or a user who installed the plugin from a
# clone), or '': the nearest folder above this lib folder that is a clone; else, when the plugin runs from Claude Code's
# plugin cache (<plugins>\cache\<marketplace>\<plugin>\<version>), the folder of that marketplace's directory source
# in <plugins>\known_marketplaces.json, when it is a clone - the cache holds the plugin only, not the clone.
# Find-DeskcheckSource and Get-DeskcheckSourceKind both go through it.
function Find-PluginClone {
    $dir = $PSScriptRoot
    while ($dir) {
        if (Test-DeskcheckClone $dir) { return $dir }
        $dir = Split-Path -Parent $dir
    }
    Find-MarketplaceClone (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
}

# The folder of the directory-source marketplace a plugin in Claude Code's plugin cache was installed from: $PluginRoot is
# <plugins>\cache\<marketplace>\<plugin>\<version>, and <plugins>\known_marketplaces.json gives <marketplace> a source of
# kind directory. The folder's full path (a drive root keeps its backslash), or '' (not in a cache, no such file, another
# kind of source, no such folder, unreadable JSON). Find-MarketplaceClone and Find-MarketplaceRelease read it.
function Get-MarketplaceFolder([string]$PluginRoot) {
    # Each parent is checked before the next Split-Path: a plugin root near a drive root (D:\plugin) runs out of
    # parents, and Split-Path refuses an empty path.
    $pluginDir = if ($PluginRoot) { Split-Path -Parent $PluginRoot } else { '' }
    $marketDir = if ($pluginDir) { Split-Path -Parent $pluginDir } else { '' }
    $cache = if ($marketDir) { Split-Path -Parent $marketDir } else { '' }
    $plugins = if ($cache) { Split-Path -Parent $cache } else { '' }
    if (-not $plugins -or (Split-Path -Leaf $cache) -ne 'cache') { return '' }
    $known = Join-Path $plugins 'known_marketplaces.json'
    if (-not (Test-Path -LiteralPath $known -PathType Leaf)) { return '' }
    try { $doc = [IO.File]::ReadAllText($known) | ConvertFrom-Json } catch { return '' }
    $name = Split-Path -Leaf $marketDir
    if (-not $doc -or -not $doc.PSObject.Properties[$name]) { return '' }
    $entry = $doc.$name
    if (-not $entry -or -not $entry.PSObject.Properties['source']) { return '' }
    $src = $entry.source
    if (-not $src -or -not $src.PSObject.Properties['source'] -or -not $src.PSObject.Properties['path']) { return '' }
    if ([string]$src.source -ne 'directory' -or -not [string]$src.path) { return '' }
    $path = [string]$src.path
    # A relative path is read from the plugins folder that holds known_marketplaces.json, never from the folder setup
    # runs in. Claude Code itself writes the full path, also for `claude plugin marketplace add .\<folder>`
    # (measured on Claude Code 2026-11-28); a relative one comes, for example, from a hand-edited file.
    try { if (-not [IO.Path]::IsPathRooted($path)) { $path = [IO.Path]::GetFullPath((Join-Path $plugins $path)) } } catch { return '' }
    # A path Resolve-Path cannot take (\\?\D:\...) is no folder here, not a raw error.
    try {
        if (-not (Test-Path -LiteralPath $path -PathType Container)) { return '' }
        $full = (Resolve-Path -LiteralPath $path).ProviderPath
        # Join-Path refuses a \\?\ path (no drive), as every caller's checks would: such a folder is none here.
        $null = Join-Path $full 'x'
    } catch { return '' }
    # A folder at a drive root keeps its backslash: D: alone is the current folder on D.
    if ($full.Length -gt 3) { $full.TrimEnd('\') } else { $full }
}

# The clone a plugin in Claude Code's plugin cache was installed from: the marketplace's directory source
# (Get-MarketplaceFolder) when it is a Deskcheck clone, else ''.
function Find-MarketplaceClone([string]$PluginRoot) {
    $dir = Get-MarketplaceFolder $PluginRoot
    if ($dir -and (Test-DeskcheckClone $dir)) { $dir } else { '' }
}

# The unpacked release this plugin was installed from, else ''. The archive carries the plugin (skills\claude)
# and its marketplace file, so the folder a developer unpacked and added with `claude plugin marketplace add` is the
# release. Two places name it: Claude Code reads a directory marketplace's plugin in place (2.1.332: readFromFolder
# <folder>\skills\claude), so the folder two levels above a plugin root at <folder>\skills\claude; and, for a
# plugin in the cache, the marketplace's directory source (Get-MarketplaceFolder). Either is taken only when it is a
# release of the plugin's version that holds the runner and the fleet, adapters and nuget folders (the archive's
# layout), and no Deskcheck clone (a clone is Find-PluginClone's).
function Find-MarketplaceRelease {
    $plugin = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
    $candidates = @()
    $skills = Split-Path -Parent $plugin
    if ((Split-Path -Leaf $plugin) -eq 'claude' -and $skills -and (Split-Path -Leaf $skills) -eq 'skills') {
        $up = Split-Path -Parent $skills
        if ($up) { $candidates += $up }
    }
    $candidates += Get-MarketplaceFolder $plugin
    foreach ($dir in $candidates) {
        if ($dir -and (Test-MarketplaceRelease $dir)) { return $dir }
    }
    ''
}

# The top-level names of the release archive deskcheck-<version>.zip as build\Build-Release.ps1 writes it:
# a folder install copies only these, so an archive unpacked "here" into Downloads never takes the user's files with
# it. build\tests\Build-Release.Tests.ps1 pins this list to the archive's top-level entries.
function Get-ReleaseEntries {
    @('deskcheck-release.json', 'README.txt', 'LICENSE', 'NOTICE', '.claude-plugin', 'runner', 'fleet', 'adapters', 'nuget', 'skills', 'docs', 'samples')
}

# The folders of the archive's layout a release holds besides its runner: Test-MarketplaceRelease and
# Switch-DeskcheckPlugin.ps1 (which never switches the plugin onto a release setup would not take) read the same list.
function Get-ReleaseLayoutFolders { @('fleet\Deskcheck.Fleet', 'adapters', 'nuget') }

# Whether $Dir is an unpacked release of the plugin's version in the archive's layout and no clone (Find-MarketplaceRelease).
function Test-MarketplaceRelease([string]$Dir) {
    $version = Get-ReleaseVersion $Dir
    if (-not $version -or $version -ne (Get-PluginVersion)) { return $false }
    if (-not (Test-ReleaseRunner $Dir) -or (Test-DeskcheckClone $Dir)) { return $false }
    foreach ($sub in Get-ReleaseLayoutFolders) {
        if (-not (Test-Path -LiteralPath (Join-Path $Dir $sub) -PathType Container)) { return $false }
    }
    $true
}

# The root of the Deskcheck source (a clone or an unpacked release; see Find-DeskcheckSource): what the fleet scripts use.
function Find-DeskcheckClone([string]$DeskcheckRoot, [string]$ProjectRoot = '') { (Find-DeskcheckSource $DeskcheckRoot $ProjectRoot).root }

# Whether an item of the file system is a symbolic link or a junction. Only those two: a file or folder OneDrive keeps in
# the cloud is a reparse point too, and it is the file itself.
function Test-LinkItem($Item) {
    ($Item.Attributes -band [IO.FileAttributes]::ReparsePoint) -and @('SymbolicLink', 'Junction') -contains $Item.LinkType
}

# The first part of $RelativePath below $Root that is a link ('.deskcheck', '.github' or the file itself; / between the
# names), or $null. The link is looked at, never what it leads to.
function Get-LinkPart([string]$Root, [string]$RelativePath) {
    $at = $Root
    $part = ''
    foreach ($name in $RelativePath.Replace('\', '/').Split('/')) {
        $at = Join-Path $at $name
        $part = if ($part) { "$part/$name" } else { $name }
        $item = Get-Item -LiteralPath $at -Force -ErrorAction SilentlyContinue
        if (-not $item) { return $null }
        if (Test-LinkItem $item) { return $part }
    }
    $null
}

# Refuses setup.file_is_link when a path a script is about to write or empty lies behind a link in the project: a
# repository can hold a linked .deskcheck, and the write or the delete would hit the folder it leads to.
function Assert-NoLink([string]$Root, [string[]]$RelativePaths) {
    foreach ($relative in $RelativePaths) {
        $link = Get-LinkPart $Root $relative
        if (-not $link) { continue }
        Exit-Refused 'setup.file_is_link' "$link in $Root is a link, so writing $relative would change what the link leads to; nothing was written: put a folder or file of its own in the link's place, then run the setup again" ([ordered]@{ file = $link; path = $relative })
    }
}

# What to do about a machine path setup does not trust, by the reason's Kind (Get-MachinePathDistrustReason), never by its
# words; '' for a kind it does not know. No text may lead to the loss of what the path holds: it may be another
# account's golden image, its VMs or the only copy of its passwords. The fleet module says the same of the machine file
# (Get-GuiFleetMachineFileRemedy), the runner too (MachineFileTrust.cs).
function Get-MachinePathAdvice($Reason) {
    $path = $Reason.Path
    switch ($Reason.Kind) {
        'owner' {
            $text = 'Leave it where it is: it may belong to a fleet in use, and the passwords setup keeps open only for the account that wrote them. ' +
                "Run setup as that account. Or, when that account's user or the machine's administrator confirms it, make Administrators its owner " +
                "from an elevated prompt (icacls `"$path`" /setowner *S-1-5-32-544)"
            # The old owner's own rule outlives /setowner, and these two files steer the elevated phases. Never for the
            # other files: /reset would give the credential and the readiness record the folder's rules for their own.
            if (-not $Reason.IsFolder -and (Split-Path $path -Leaf) -in 'deskcheck.local.toml', 'golden-projects.json') {
                "$text, then drop the rights the old owner has on it (icacls `"$path`" /reset). Its text stays; read it, and correct what is wrong, before setup runs again"
            } else { "$text; what it holds stays" }
        }
        'link' {
            $text = 'Leave it as it is and ask who made it: a fleet may reach its golden image and its VMs through it. Deskcheck needs a real file in a real folder at this path'
            if ($Reason.IsFolder) { $text } else { "$text. Windows marks a file that a cloud service keeps (OneDrive) the same way" }
        }
        { $_ -in 'unreadable', 'no-owner' } {
            'Whose it is cannot be told, and it may be a good one: before you change anything, look at its owner ' +
            "(cmd /c dir /q `"$path`") and its rights (icacls `"$path`") from an elevated prompt"
        }
        default { '' }
    }
}

# Get-MachinePathDistrustReason as a refusal: an exception that names its own code (setup.machine_untrusted), so
# Get-FleetPathsOrRefuse tells it from every other failure of Get-FleetPaths.
function Assert-MachinePathTrusted([string[]]$Paths) {
    $distrust = Get-MachinePathDistrustReason $Paths
    if (-not $distrust) { return }
    $reason = $distrust.Text
    $said = @($reason, (Get-MachinePathAdvice $distrust) | Where-Object { $_ }) -join '. '
    $e = New-Object InvalidOperationException "the machine folder is not to be trusted: $said"
    $e.Data['setup_code'] = 'setup.machine_untrusted'
    $e.Data['reason'] = $reason
    throw $e
}

# A file's or folder's owner and access rules, and a folder's rules set. Not Get-Acl and Set-Acl: a Windows PowerShell
# that inherits PowerShell 7's module path cannot load the module they are in (Get-PathOwnerSid, MachinePathTrust.ps1).
function Get-PathAcl([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
    if ($PSVersionTable.PSEdition -eq 'Core') { [IO.FileSystemAclExtensions]::GetAccessControl($item) } else { $item.GetAccessControl() }
}
function Set-FolderAcl([string]$Folder, [Security.AccessControl.DirectorySecurity]$Acl) {
    $item = Get-Item -LiteralPath $Folder -Force -ErrorAction Stop
    if ($PSVersionTable.PSEdition -eq 'Core') { [IO.FileSystemAclExtensions]::SetAccessControl($item, $Acl) } else { $item.SetAccessControl($Acl) }
}

# The owner of $Path as a name (BUILTIN\Administrators), or its SID where the account has no name any more.
function Get-PathOwnerName([string]$Path) {
    $sid = Get-PathOwnerSid $Path
    try { (New-Object Security.Principal.SecurityIdentifier $sid).Translate([Security.Principal.NTAccount]).Value } catch { $sid }
}

# The access rules the elevated phases give %ProgramData%\Deskcheck: Administrators and SYSTEM full control, the
# account the fleet is for Modify over what is in it but only read and write on the folder itself (with DELETE
# there it could rename the folder, and the readiness record, which has rules of its own, would leave its path), every
# account read, the creator of a file or folder in it full control over that one; none inherited from %ProgramData%,
# whose Users may create files and folders anywhere below it. $Folder is made when missing; one that is not to be
# trusted is refused, never taken over. -AdministratorsOwner (the elevated phases) makes Administrators its owner in the
# same call: an owner may always change the rules, so a folder the fleet's account owns (made before setup, or by an
# elevated New-Item where Windows leaves the user as owner) would let it grant itself DELETE and rename the folder.
function Set-MachineFolderAcl([string]$Folder, [string]$ForUser, [switch]$AdministratorsOwner) {
    Assert-MachinePathTrusted @($Folder)
    if (-not (Test-Path -LiteralPath $Folder)) { New-Item -ItemType Directory -Force -Path $Folder | Out-Null }
    Assert-MachinePathTrusted @($Folder)
    $inherit = [Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
    $none = [Security.AccessControl.PropagationFlags]::None
    $allow = [Security.AccessControl.AccessControlType]::Allow
    $rule = { param($Who, $Rights, $Propagation)
        New-Object Security.AccessControl.FileSystemAccessRule($Who, [Security.AccessControl.FileSystemRights]$Rights, $inherit, $Propagation, $allow) }
    $sid = { param($Value) New-Object Security.Principal.SecurityIdentifier $Value }
    $rules = Get-RecordRules
    $acl = New-Object Security.AccessControl.DirectorySecurity
    $acl.SetAccessRuleProtection($true, $false)
    if ($AdministratorsOwner) { $acl.SetOwner((& $sid $rules.owner)) }
    foreach ($full in @($rules.full_control)) { $acl.AddAccessRule((& $rule (& $sid $full) 'FullControl' $none)) }
    $acl.AddAccessRule((& $rule (& $sid 'S-1-3-0') 'FullControl' ([Security.AccessControl.PropagationFlags]::InheritOnly)))
    $user = New-Object Security.Principal.NTAccount $ForUser
    $acl.AddAccessRule((& $rule $user 'Modify' ([Security.AccessControl.PropagationFlags]::InheritOnly)))
    $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($user,
                [Security.AccessControl.FileSystemRights]'ReadAndExecute, Write', [Security.AccessControl.InheritanceFlags]::None, $none, $allow)))
    $acl.AddAccessRule((& $rule (& $sid 'S-1-5-32-545') 'ReadAndExecute' $none))
    Set-FolderAcl $Folder $acl
}

# True when the machine folder's own rules are not yet Set-MachineFolderAcl -AdministratorsOwner's in what matters:
# rules inherited, an owner not among record-rules.json's trusted_owners (or none that can be read: an owner may
# always change the rules), or an allow rule on the folder itself that lets an account without full_control delete or
# rename it, delete what is in it through it, or change its rules or owner. A machine set up before 0.1.5 gave the
# fleet's account Modify on the folder itself (DELETE); a rule only for what is in the folder (InheritOnly) is not the folder's.
function Test-MachineFolderNeedsRules($Acl) {
    if (-not $Acl.AreAccessRulesProtected) { return $true }
    $rules = Get-RecordRules
    $full = @($rules.full_control)
    $owner = $Acl.GetOwner([Security.Principal.SecurityIdentifier])
    if ($null -eq $owner -or @($rules.trusted_owners) -notcontains $owner.Value) { return $true }
    # GENERIC_ALL (0x10000000) holds them all; GENERIC_WRITE maps to no right among them on a folder, so unlike the
    # record's check (Set-DeskcheckFleetRecord.ps1 $Changing, which also asks for writes) it is not asked here
    $removing = [long]([Security.AccessControl.FileSystemRights]'Delete, DeleteSubdirectoriesAndFiles, ChangePermissions, TakeOwnership') -bor 0x10000000
    foreach ($r in @($Acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]))) {
        if ($r.AccessControlType -ne 'Allow' -or $full -contains $r.IdentityReference.Value) { continue }
        if ($r.PropagationFlags -band [Security.AccessControl.PropagationFlags]::InheritOnly) { continue }
        if (([long]$r.FileSystemRights -band $removing) -ne 0) { return $true }
    }
    $false
}

# An elevated phase's first step on the machine folder: Set-MachineFolderAcl, or the phase ends refused
# (setup.machine_untrusted for a folder another account owns or a reparse point; setup.machine_acl when the rules could
# not be set). Nothing under the tests' seam (DESKCHECK_SETUP_PROGRAMDATA), whose folder is the test account's.
function Initialize-MachineFolder($Paths, [string]$ForUser) {
    if ($env:DESKCHECK_SETUP_PROGRAMDATA) { return }
    try { Set-MachineFolderAcl $Paths.machine_dir $ForUser -AdministratorsOwner }
    catch {
        if ($_.Exception.Data['setup_code'] -eq 'setup.machine_untrusted') {
            Exit-Refused 'setup.machine_untrusted' $_.Exception.Message ([ordered]@{ reason = $_.Exception.Data['reason'] })
        }
        Exit-Refused 'setup.machine_acl' "the access rules of $($Paths.machine_dir) could not be set: $($_.Exception.Message)" ([ordered]@{ folder = $Paths.machine_dir })
    }
}

# One fleet per machine: its names and paths. The machine folder is %ProgramData%\Deskcheck, or
# DESKCHECK_SETUP_PROGRAMDATA\Deskcheck (the tests' seam); DESKCHECK_SETUP_BUILD_VM names another build VM (the
# tests' seam: a name no machine has, so a test that reaches Hyper-V never touches a real build VM; a named group's
# is that name and -<G>). $Group '' is the default group; a named group has its own golden, record, build VM,
# lane prefix and address block (its ip_block in the machine file's [fleet.groups.<g>] table). A named group's table may
# keep its golden and VMs on another drive (storage: <storage>\golden\<g>, <storage>\vms) and skip the .previous copy
# of a rebuilt golden (keep_previous = false); keep_previous is $true for every group that does not say false.
function Get-FleetPaths([string]$Group = '') {
    if (-not (Test-GroupName $Group)) { throw "not a lane group name: '$Group'" }
    $programData = if ($env:DESKCHECK_SETUP_PROGRAMDATA) { $env:DESKCHECK_SETUP_PROGRAMDATA } else { $env:ProgramData }
    $machine = Join-Path $programData 'Deskcheck'
    $machineFile = Join-Path $machine 'deskcheck.local.toml'
    # Before the machine file is read: it may move the golden and the VM store.
    Assert-MachinePathTrusted @($machine, $machineFile)
    $paths = [ordered]@{
        machine_dir     = $machine
        vm_store        = Join-Path $machine 'vms'
        golden_dir      = Join-Path $machine 'golden'
        golden          = Join-Path $machine 'golden\deskcheck-gui-golden.vhd'
        golden_projects = Join-Path $machine 'golden\golden-projects.json'
        db_secrets      = Join-Path $machine 'golden\database-secrets.clixml'
        credential      = Join-Path $machine 'guest-admin.cred'
        machine_file    = $machineFile
        record          = Join-Path $machine 'fleet-readiness.json'
        build_vm        = if ($env:DESKCHECK_SETUP_BUILD_VM) { $env:DESKCHECK_SETUP_BUILD_VM } else { 'DESKCHECK-GUI-BUILD' }
        build_computer  = 'DESKCHECK-BUILD'
        lane_prefix     = 'DESKCHECK-GUI-'
        switch          = 'Deskcheck-GUI-Internal'
        nat             = 'Deskcheck-GUI-NAT'
        subnet          = '192.168.230'
        build_address   = '192.168.230.10'
        guest_root      = 'C:\deskcheck'
        console_user    = 'deskcheck'
        admin_user      = 'Administrator'
        group           = $Group
        max_lanes       = 89
        keep_previous   = $true
    }
    if ($Group) {
        $upper = $Group.ToUpperInvariant()
        $dir = Join-Path $machine ('golden\' + $Group)
        $paths.golden_dir = $dir
        $paths.golden = Join-Path $dir 'deskcheck-gui-golden.vhd'
        $paths.golden_projects = Join-Path $dir 'golden-projects.json'
        $paths.build_vm = if ($env:DESKCHECK_SETUP_BUILD_VM) { "$($env:DESKCHECK_SETUP_BUILD_VM)-$upper" } else { "DESKCHECK-BUILD-$upper" }
        $paths.build_computer = "DCKB-$upper"
        $paths.lane_prefix = "DESKCHECK-$upper-"
        $paths.max_lanes = 15
        $text = if (Test-Path -LiteralPath $machineFile -PathType Leaf) { [IO.File]::ReadAllText($machineFile) } else { '' }
        $block = Get-FleetGroupBlock $text $Group
        $paths.ip_block = $block
        $paths.build_address = if ($null -ne $block) { '{0}.{1}' -f $paths.subnet, (100 + 16 * ($block - 1)) } else { $null }
        $table = Get-FleetGroupTable $text $Group
        $paths.keep_previous = Get-TableKeepPrevious $table
        $storage = Get-TableStorage $table $Group (Get-FleetGroupTable $text $Group -AsWritten)['storage']
        if ($storage) {
            # [IO.Path]::Combine, not Join-Path: Join-Path fails on a drive this machine does not have now.
            $paths.vm_store = [IO.Path]::Combine($storage, 'vms')
            $paths.golden_dir = [IO.Path]::Combine($storage, 'golden', $Group)
            $paths.golden = [IO.Path]::Combine($paths.golden_dir, 'deskcheck-gui-golden.vhd')
            $paths.golden_projects = [IO.Path]::Combine($paths.golden_dir, 'golden-projects.json')
        }
    }
    # Every machine path a phase reads or writes as administrator: the golden's records, the credential, the record and
    # the folders the VMs live in.
    Assert-MachinePathTrusted @($paths.golden_dir, $paths.golden_projects, $paths.db_secrets, $paths.credential, $paths.record, $paths.vm_store)
    $paths
}

# Get-FleetPaths for a phase script: a group table whose storage it refuses ends the script in the setup.bad_storage
# envelope (exit 1), naming the group and the key as written, instead of a raw PowerShell error. Any other failure (the
# machine file cannot be read, a key in it is not a value setup can use, the plugin's own rules file cannot be used:
# Get-RecordRules) is setup.machine_file_unreadable, in its own words: only a refused storage points at the storage key.
function Get-FleetPathsOrRefuse([string]$Group = '') {
    try { Get-FleetPaths $Group }
    catch {
        if ($_.Exception.Data['setup_code'] -eq 'setup.machine_untrusted') {
            Exit-Refused 'setup.machine_untrusted' $_.Exception.Message ([ordered]@{ group = $Group; reason = $_.Exception.Data['reason'] })
        }
        if ($_.Exception.Data['setup_code'] -ne 'setup.bad_storage') {
            Exit-Refused 'setup.machine_file_unreadable' $_.Exception.Message ([ordered]@{ group = $Group })
        }
        Exit-Refused 'setup.bad_storage' $_.Exception.Message ([ordered]@{ group = $Group; storage = $_.Exception.Data['storage'] })
    }
}

# A refused storage key: an exception that names its own code and the key as written, so Get-FleetPathsOrRefuse tells
# it from every other failure of Get-FleetPaths.
function New-BadStorageError([string]$Message, [string]$Written) {
    $e = New-Object InvalidOperationException $Message
    $e.Data['setup_code'] = 'setup.bad_storage'
    $e.Data['storage'] = $Written
    $e
}

# A TOML value as written, without a trailing comment: a leading quoted string with its quotes and whatever follows it
# up to the comment (so 'D:\a'x or 'D:\a''b' is named whole), else the bare text.
function Get-WrittenValue([string]$Raw) {
    if ($Raw -match '\A("(?:[^"\\]|\\.)*"|''[^'']*'')(.*)\z') {
        return ($Matches[1] + ($Matches[2] -replace '\s*#.*$', '')).TrimEnd()
    }
    ($Raw -replace '\s*#.*$', '').Trim()
}

# A group table's storage: the folder its golden and VMs live in, without a trailing backslash; $null when the
# table has none. Only one form is taken (an allow-list): a single-quoted absolute folder on a drive
# this machine has now and that is a fixed one. Anything else - double quotes or no quotes (TOML reads escapes in
# double quotes and the runner then refuses the file), a multi-line literal, text other than a comment after the
# closing quote, relative, UNC, a bare drive, a '..' segment, a drive this
# machine does not have now (an elevated phase does not see the user's mapped or SUBST letters), a network, removable
# or RAM drive - is refused as setup.bad_storage, naming the table and the key as written (without a trailing
# comment), so no VM step ever runs on a folder the key did not mean. $Raw is the key's text as written.
function Get-TableStorage([Collections.IDictionary]$Table, [string]$Group, [string]$Raw = '') {
    if (-not $Table.Contains('storage')) { return $null }
    $written = Get-WrittenValue $Raw
    $pre = "[fleet.groups.$Group] storage: write it"
    if ($written.StartsWith('"')) {
        throw (New-BadStorageError "$pre in single quotes ('D:\...'): in double quotes TOML reads a backslash as an escape, found $written" $written)
    }
    if (-not $written.StartsWith("'")) { throw (New-BadStorageError "$pre in single quotes ('D:\...'), it has none: found $written" $written) }
    if ($written.StartsWith("'''")) {
        throw (New-BadStorageError "$pre as one single-quoted value ('D:\...'), not a multi-line literal, found $written" $written)
    }
    # One literal and nothing after it but a comment: 'D:\a'x, 'D:\a' 'x' or 'D:\a''b' named a folder
    # the key did not mean.
    if ($written -notmatch "\A'[^']*'\z") {
        throw (New-BadStorageError "$pre as one single-quoted value ('D:\...') with nothing after it but a comment, found $written" $written)
    }
    $text = [string]$Table['storage']
    $bad = ($text -notmatch '\A[A-Za-z]:\\') -or
        (@($text.Split('\') | Where-Object { $_ -eq '..' }).Count -gt 0) -or ($text.IndexOfAny([IO.Path]::GetInvalidPathChars()) -ge 0) -or
        ($text.Substring(3) -match '[:*?"<>|]')
    if ($bad) { throw (New-BadStorageError "[fleet.groups.$Group] storage: an absolute folder on a local drive (D:\...), found '$text'" $written) }
    $root = $text.Substring(0, 3).ToUpperInvariant()
    $type = Get-StorageDriveType $root
    if (-not $type) { throw (New-BadStorageError "[fleet.groups.$Group] storage: $root is not a drive on this machine now; the golden and VMs need a fixed local drive" $written) }
    if ($type -ne 'Fixed') { throw (New-BadStorageError "[fleet.groups.$Group] storage: $root is a $type drive; the golden and VMs need a fixed local drive" $written) }
    $trimmed = $text.TrimEnd('\')
    if ($trimmed.Length -eq 2) { return $text }
    $trimmed
}

# The type of a drive root (D:\) as [IO.DriveInfo] names it (Fixed, Network, Removable, ...), or $null when this machine
# has no such drive now (the key is then refused). Get-TableStorage's test seam.
function Get-StorageDriveType([string]$Root) {
    try {
        $type = (New-Object IO.DriveInfo $Root).DriveType
        if ($type -eq [IO.DriveType]::NoRootDirectory) { return $null }
        [string]$type
    } catch { $null }
}

# A group table's keep_previous: $false only for a bare false; anything else (absent, true, a string) keeps the copy.
function Get-TableKeepPrevious([Collections.IDictionary]$Table) {
    -not ($Table.Contains('keep_previous') -and $Table['keep_previous'] -is [bool] -and -not $Table['keep_previous'])
}

# A group table's ip_block when it is a whole number 1 to 9, else $null: a block outside 1..9 is none, refused or
# replaced as a missing one.
function Get-TableIpBlock([Collections.IDictionary]$Table) {
    if ($Table.Contains('ip_block') -and $Table['ip_block'] -is [int] -and $Table['ip_block'] -ge 1 -and $Table['ip_block'] -le 9) {
        return [int]$Table['ip_block']
    }
    $null
}

# A group's own address block: its table's ip_block (Get-TableIpBlock), or $null when it has none or a table before
# it in the file holds the same block (two groups on one block would share their addresses; the first keeps it).
function Get-FleetGroupBlock([string]$TomlText, [string]$Group) {
    $block = Get-TableIpBlock (Get-FleetGroupTable $TomlText $Group)
    if ($null -eq $block) { return $null }
    foreach ($g in @(Get-FleetGroupNames $TomlText)) {
        if ($g -ceq $Group) { break }
        if ((Get-TableIpBlock (Get-FleetGroupTable $TomlText $g)) -eq $block) { return $null }
    }
    $block
}

# A group table's cores_per_vm when it is a whole number 1 to 16, else $null (none recorded).
function Get-TableCoresPerVm([Collections.IDictionary]$Table) {
    if ($Table.Contains('cores_per_vm') -and $Table['cores_per_vm'] -is [int] -and $Table['cores_per_vm'] -ge 1 -and $Table['cores_per_vm'] -le 16) {
        return [int]$Table['cores_per_vm']
    }
    $null
}

# A group table's display scaling when it is 100, 125 or 150 as a bare integer, else $null (none recorded).
function Get-TableScaling([Collections.IDictionary]$Table) {
    if ($Table.Contains('scaling') -and $Table['scaling'] -is [int] -and $Table['scaling'] -in @(100, 125, 150)) {
        return [int]$Table['scaling']
    }
    $null
}

# A group table's regional format: the canonical culture name (CultureInfo.Name, 'uk-ua' -> 'uk-UA') of a
# specific culture, else $null (none recorded, or not one). The rule of the fleet config's regional_format key
# (Get-DeskcheckFleetConfig.ps1): a string; GetCultureInfo knows it; not neutral; a custom culture (LCID 4096, which
# Windows makes of any well-formed name) only when the system lists it among the specific cultures. This file does
# not load the fleet module, so the rule is written out here.
function ConvertTo-RegionalFormatName($Value) {
    if ($Value -isnot [string] -or [string]::IsNullOrWhiteSpace($Value)) { return $null }
    $culture = $null
    try { $culture = [Globalization.CultureInfo]::GetCultureInfo($Value.Trim()) } catch { return $null }
    $specific = [Globalization.CultureTypes]::SpecificCultures
    if ($culture.LCID -eq 4096 -and -not ([Globalization.CultureInfo]::GetCultures($specific).Name -contains $culture.Name)) {
        return $null
    }
    if ($culture.IsNeutralCulture) { return $null }
    [string]$culture.Name
}

function Get-TableRegionalFormat([Collections.IDictionary]$Table) {
    if ($Table.Contains('regional_format')) { return (ConvertTo-RegionalFormatName $Table['regional_format']) }
    $null
}

# A group table's Windows display language: the canonical tag of a specific culture, by the rule of regional_format,
# else $null (none recorded, or not one).
function Get-TableDisplayLanguage([Collections.IDictionary]$Table) {
    if ($Table.Contains('display_language')) { return (ConvertTo-RegionalFormatName $Table['display_language']) }
    $null
}

# The -DisplayLanguage a script was given, as its canonical tag ('' for none): a usage error when it is no specific
# culture, a refusal without a lane group. The fleet state, the golden and the lanes phases call it first.
function Get-AskedDisplayLanguageOrRefuse([string]$DisplayLanguage, [string]$Group) {
    if (-not $DisplayLanguage) { return '' }
    $tag = [string](ConvertTo-RegionalFormatName $DisplayLanguage)
    if (-not $tag) { Exit-Usage "-DisplayLanguage is a language tag such as uk-UA (a specific culture): '$DisplayLanguage'" }
    if (-not $Group) {
        Exit-Refused 'setup.display_language_default_group' 'the default group runs en-US: a display language belongs to a named lane group (/deskcheck:golden -Group <g> -DisplayLanguage <tag>, then /deskcheck:lanes)' ([ordered]@{ asked = $tag })
    }
    $tag
}

# The languages a golden holds, from the list its record gives: none listed (sealed before it listed them) is en-US alone.
function Resolve-GoldenLanguages($Listed) {
    $languages = @($Listed | Where-Object { $_ } | ForEach-Object { [string]$_ })
    if (-not $languages.Count) { $languages = @('en-US') }
    $languages
}

# A lane group's Windows display language against its golden: the one answer, printed by the fleet state as language and
# read from there by the golden and lanes phases and their skills. Whether the kept build VM holds the language is
# another fact, the golden plan's own (Get-BuildVmHeldLanguages in New-DeskcheckGolden.ps1). Every field is always there:
#   asked: -DisplayLanguage, or $null.   wanted: the group's language, asked, else recorded; $null for none and for the
#         default group, which runs en-US ([fleet] display_language is no key).
#   needs_pack: wanted, unless it is en-US, which every golden holds; else $null.
#   in_golden: no pack is needed, or the golden lists that language.
#   pack_table: 'present', 'absent' or 'unreadable' (pack_table_error says why): the machine file's
#         [fleet.language_packs.<needs_pack>]; $null when no pack is needed.
#   differs: finished lanes run another language than the asked one (none recorded: en-US).
#   ask: who asks the developer for it - 'golden' before the group's first build begins, else 'lanes' - or $null when
#         it is asked, recorded or settled by finished lanes.
function Compare-GoldenLanguage([string]$Group, [string]$Asked, [string]$Recorded, [bool]$HasGolden, $GoldenLanguages,
    [string]$MachineText, [int]$FinishedLanes, [bool]$BuildBegun) {
    $askedTag = $null
    $recordedTag = $null
    if ($Group) {
        $askedTag = ConvertTo-RegionalFormatName $Asked
        $recordedTag = ConvertTo-RegionalFormatName $Recorded
    }
    $wanted = if ($askedTag) { $askedTag } else { $recordedTag }
    $needs = if ($wanted -and $wanted -ne 'en-US') { $wanted } else { $null }
    $inGolden = -not $needs -or ($HasGolden -and @(Resolve-GoldenLanguages $GoldenLanguages) -contains $needs)
    $table = $null
    $tableError = $null
    if ($needs) {
        try {
            $packs = @(Get-FleetLanguagePacks $MachineText | Where-Object { [string]$_.language -eq $needs })
            $table = if ($packs.Count) { 'present' } else { 'absent' }
        }
        catch {
            $table = 'unreadable'
            $tableError = $_.Exception.Message
        }
    }
    $lanesRun = if ($recordedTag) { $recordedTag } else { 'en-US' }
    $ask = $null
    if ($Group -and -not $wanted -and -not $FinishedLanes) { $ask = if ($HasGolden -or $BuildBegun) { 'lanes' } else { 'golden' } }
    [ordered]@{ asked = $askedTag; wanted = $wanted; needs_pack = $needs; in_golden = [bool]$inGolden; pack_table = $table
        pack_table_error = $tableError; differs = [bool]($askedTag -and $FinishedLanes -and $askedTag -ne $lanesRun); ask = $ask }
}

# The languages a group's golden holds, from the fleet state's golden record (Resolve-GoldenLanguages).
function Get-StateGoldenLanguages($State) {
    Resolve-GoldenLanguages (Get-Property (Get-Property $State 'golden') 'languages')
}

# Whether a lane is finished: it has its golden-idle checkpoint (golden_idle not false; a lane Hyper-V could not read
# counts as finished, so no clone runs over it). The one rule for every reader of a lane's golden_idle: the fleet state
# (Get-DeskcheckFleetState.ps1: its golden_idle and its next phase), the lanes phase (which lanes it clones again), the
# setting checks of the lanes and golden phases (Get-StateFinishedLanes) and the new-lanes hook (which lanes it takes;
# it leaves a lane Hyper-V could not read out first, as not_read, by its golden_idle_fault).
function Test-StateLaneFinished($Lane) {
    # A lane is parsed JSON (the fleet state, the facts) or a dictionary (the fleet state while it is built).
    $idle = if ($Lane -is [Collections.IDictionary]) { $Lane['golden_idle'] } else { Get-Property $Lane 'golden_idle' }
    $idle -ne $false
}

# The names of a group's finished lanes in the fleet state (Test-StateLaneFinished). A lane keeps its scaling, regional
# format, display language and RDP probe from its golden-idle, so only these refuse another one (the lanes and the
# golden phases); an unfinished lane is removed and cloned from scratch with the asked ones (clone-gui-vm.ps1
# -Recreate).
function Get-StateFinishedLanes($State) {
    @($State.lanes | Where-Object { Test-StateLaneFinished $_ } | ForEach-Object { [string]$_.name })
}

# The names of a group's unfinished lanes in the fleet state: the others (Test-StateLaneFinished).
function Get-StateUnfinishedLanes($State) {
    @($State.lanes | Where-Object { -not (Test-StateLaneFinished $_) } | ForEach-Object { [string]$_.name })
}

# Why a display language other than the one a group's lanes were made with is refused while it has finished lanes (the lanes
# and the golden phases' setup.display_language_differs), with the way to change it by hand.
# The refusal's text when the lanes of -Group run another display language than -Asked. A golden that holds -Asked
# (-InGolden, the fleet state's language.in_golden): each lane's golden-idle is re-taken in it. One that does not
# (-GoldenLanguages names what it holds, of Get-StateGoldenLanguages): a re-take cannot set a language the guest lacks,
# so the group's table names it and the golden is built again with -Replace (its pack installed, the lanes removed),
# then the lanes are made again.
function Get-DisplayLanguageDiffersMessage([string]$Recorded, [string]$Asked, [string]$Group, [bool]$InGolden, [string[]]$GoldenLanguages) {
    $recordedText = if ($Recorded) { "run in $Recorded" } else { 'have none recorded' }
    if (-not $InGolden) {
        return ("the lanes of this group $recordedText, not ${Asked}: a lane keeps the display language of its golden-idle, " +
            "and this group's golden image holds $($GoldenLanguages -join ', '), not $Asked, so a re-take of golden-idle cannot set it. " +
            "To change it, write display_language = `"$Asked`" into the group's table ([fleet.groups.$Group]), run " +
            "/deskcheck:golden -Group $Group -Replace, which installs its language pack (the machine file's " +
            "[fleet.language_packs.$Asked] table) into the golden image and removes the lanes, then /deskcheck:lanes -Group $Group " +
            "to make them again")
    }
    "the lanes of this group $recordedText, not ${Asked}: a lane keeps the display language of its golden-idle. " +
        "To change it, write display_language = `"$Asked`" into the group's table, and for each lane (off " +
        "between runs), while no run holds it (Health shows no lease), restore its golden-idle - the one Get-VMSnapshot -VMName <lane> lists: " +
        "golden-idle, or golden-idle-new or -old after a re-take that stopped - and start it " +
        "(Restore-VMSnapshot -VMName <lane> -Name <the golden-idle checkpoint Get-VMSnapshot lists> " +
        "-Confirm:`$false; Start-VM <lane>), then run " +
        "take-golden-idle.ps1 -Force -DisplayLanguage $Asked -Name <lane>"
}

# A group table's rdp_probe: $true or $false when written bare, else $null (none recorded).
function Get-TableRdpProbe([Collections.IDictionary]$Table) {
    if ($Table.Contains('rdp_probe') -and $Table['rdp_probe'] -is [bool]) { return [bool]$Table['rdp_probe'] }
    $null
}

# A lane's address: .10+N for the default group, the group's block address for a named one.
function Get-LaneAddress($Paths, [int]$N) {
    if (-not $Paths.group) { return '{0}.{1}' -f $Paths.subnet, (10 + $N) }
    if ($null -eq $Paths.ip_block) { throw "lane group '$($Paths.group)' has no ip_block" }
    '{0}.{1}' -f $Paths.subnet, (100 + 16 * ($Paths.ip_block - 1) + $N)
}

# '' is the default group; else 1 to 8 characters, a letter first, lower case and digits, nothing after them (\z: a
# final line break would split the table's header), and not gui or build (they would collide with the default
# group's VM names) or work (golden\work is the default golden's build folder).
function Test-GroupName([string]$Group) {
    if ($Group -eq '') { return $true }
    ($Group -cmatch '\A[a-z][a-z0-9]{0,7}\z') -and ($Group -notin @('gui', 'build', 'work'))
}

# Whether a VM name is a lane of this group: the prefix and two ASCII digits, DESKCHECK-GUI-01 or DESKCHECK-FB5-01,
# the names a run leases ({0:D2}); DESKCHECK-FB5-015 is none (in a named group, a stray VM).
function Test-LaneName([string]$Name, [string]$Group = '') {
    $prefix = if ($Group) { 'DESKCHECK-' + $Group.ToUpperInvariant() } else { 'DESKCHECK-GUI' }
    $Name -match ('\A' + [regex]::Escape($prefix) + '-[0-9]{2}\z')
}

# A table header's regex for a dotted name: each part bare or quoted, spaces around the dots and inside the
# brackets, a comment after it ([fleet.groups.fb5], [ fleet . groups . "fb5" ]  # x). $Capture: the last part is any
# group name, captured.
function Get-TomlHeaderPattern([string]$Name, [switch]$Capture) {
    $parts = @($Name -split '\.' | ForEach-Object { '["'']?' + [regex]::Escape($_) + '["'']?' })
    if ($Capture) { $parts += '["'']?([A-Za-z0-9_-]+)["'']?' }
    '^\s*\[\s*' + ($parts -join '\s*\.\s*') + '\s*\]\s*(#.*)?$'
}

# The scalar keys of [fleet] ($Group '') or [fleet.groups.<g>]: [int] for bare digits, [bool] for true/false, else
# [string] (quotes removed). An absent table gives an empty hashtable. -AsWritten: each key's text as written instead, its
# quotes and a comment after it kept. -TableName: another table's dotted name (fleet.language_packs.uk-UA) instead.
function Get-FleetGroupTable([string]$TomlText, [string]$Group = '', [switch]$AsWritten, [string]$TableName = '') {
    $table = [ordered]@{}
    if (-not $TomlText) { return $table }
    $name = if ($TableName) { $TableName } elseif ($Group) { "fleet.groups.$Group" } else { 'fleet' }
    $header = Get-TomlHeaderPattern $name
    $inside = $false
    foreach ($line in ($TomlText -split "`r?`n")) {
        # Every header ends the table before it, an [[array of tables]] one too.
        if ($line -match '^\s*\[') { $inside = ($line -cmatch $header); continue }
        if (-not $inside) { continue }
        if ($line -notmatch '^\s*([A-Za-z0-9_-]+)\s*=\s*(.*?)\s*$') { continue }
        $key = $Matches[1]
        $raw = $Matches[2]
        if ($AsWritten) { $table[$key] = $raw; continue }
        if ($raw -match '^"([^"]*)"') { $table[$key] = $Matches[1] }
        elseif ($raw -match "^'([^']*)'") { $table[$key] = $Matches[1] }
        else {
            $bare = ($raw -replace '\s*#.*$', '').Trim()
            if ($bare -match '^\d+$') { $table[$key] = [int]$bare }
            elseif ($bare -ceq 'true') { $table[$key] = $true }
            elseif ($bare -ceq 'false') { $table[$key] = $false }
            else { $table[$key] = $bare }
        }
    }
    $table
}

# The Windows language packs the machine file names for its goldens, one table per language:
#   [fleet.language_packs.uk-UA]
#   pack = 'V:\iso\uk-ua\Microsoft-Windows-Server-Language-Pack_x64_uk-ua.cab'
#   pack_sha256 = '<64 hex>'
#   basic_features = 'V:\iso\uk-ua\Microsoft-Windows-LanguageFeatures-Basic-uk-ua-Package~31bf3856ad364e35~amd64~~.cab'
#   basic_features_sha256 = '<64 hex>'
# Gives one object per table, in file order: language (the canonical tag, ConvertTo-RegionalFormatName), pack,
# pack_sha256, basic_features, basic_features_sha256. Throws, naming the table and the key, on a name that is no
# specific culture, a language named twice, a key missing or unknown, a cab path that is not an absolute .cab path in
# single quotes (TOML reads a backslash in double quotes as an escape), or a hash that is not 64 hex digits. The files
# themselves are checked by Assert-LanguagePackFiles.
$script:LanguagePackKeys = @('pack', 'pack_sha256', 'basic_features', 'basic_features_sha256')
function Get-FleetLanguagePacks([string]$TomlText) {
    $names = New-Object Collections.Generic.List[string]
    if ($TomlText) {
        foreach ($line in ($TomlText -split "`r?`n")) {
            if ($line -cmatch (Get-TomlHeaderPattern 'fleet.language_packs' -Capture)) { $names.Add($Matches[1]) }
        }
    }
    $seen = @{}
    foreach ($name in $names) {
        $where = "[fleet.language_packs.$name]"
        $tag = ConvertTo-RegionalFormatName $name
        if (-not $tag) { throw "$where of the machine file: '$name' is not a language tag such as uk-UA (a specific culture)" }
        if ($seen.ContainsKey($tag)) { throw "$where of the machine file: $tag is named more than once" }
        $seen[$tag] = $true
        $table = Get-FleetGroupTable $TomlText -TableName "fleet.language_packs.$name" -AsWritten
        foreach ($key in $table.Keys) {
            if ($script:LanguagePackKeys -notcontains $key) {
                throw "$where $key`: not a key here ($($script:LanguagePackKeys -join ', '))"
            }
        }
        $pack = [ordered]@{ language = $tag }
        foreach ($key in $script:LanguagePackKeys) {
            if (-not $table.Contains($key)) { throw "$where has no $key" }
            $written = Get-WrittenValue ([string]$table[$key])
            if ($key -like '*_sha256') {
                $value = $written -replace '\A([''"])(.*)\1\z', '$2'
                if ($value -notmatch '\A[0-9A-Fa-f]{64}\z') { throw "$where $key`: the file's SHA-256, 64 hex digits, found $written" }
            }
            else {
                $value = if ($written -match "\A'([^']*)'\z") { $Matches[1] } else { '' }
                if ($value -notmatch '\A[A-Za-z]:\\' -or $value -notmatch '\.cab\z' -or @($value.Split('\') | Where-Object { $_ -eq '..' }).Count) {
                    throw "$where $key`: an absolute path to a .cab file in single quotes ('V:\...\x.cab'), found $written"
                }
            }
            $pack[$key] = $value
        }
        [pscustomobject]$pack
    }
}

# Every cab of the given language packs (of Get-FleetLanguagePacks) is a file on this machine with the SHA-256 its table names
# (any letter case); throws naming the first file that is not, its table and key. Run before the golden phase touches
# a VM.
function Assert-LanguagePackFiles($Packs) {
    foreach ($p in @($Packs | Where-Object { $null -ne $_ })) {
        foreach ($key in 'pack', 'basic_features') {
            $file = [string]$p.$key
            $what = "$file ($key of [fleet.language_packs.$($p.language)])"
            # The golden phase runs elevated, where the user's mapped network drives are not seen.
            if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
                throw ("$what`: no such file (the cabs must be on a local volume the elevated golden phase can see, not a mapped " +
                    "network drive). This lane group's display language is $($p.language), so its golden needs the pack: restore or " +
                    "remount the cab, or give the group another display language")
            }
            $hash = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
            $named = [string]$p."$($key)_sha256"
            if ($hash -ine $named) { throw "$what`: its SHA-256 is $hash, the machine file names $named" }
        }
    }
}

# The disk reserve a machine with a small drive sets in the group's table ([fleet] for the default group):
# disk_reserve_gb, a whole number of GB from 0 to 1000, unquoted. Gives that [int], or $null when the key is absent or
# its value is anything else, which stderr then names (the caller keeps its built-in figure). The table is read as
# written, so a bare number past Int32 in it ends no read here; a caller that read the same table typed before (as
# Get-FleetPaths does for a named group) has already stopped on it.
function Get-FleetDiskReserveGb([string]$MachineFile, [string]$Group = '') {
    $text = if ($MachineFile -and (Test-Path -LiteralPath $MachineFile -PathType Leaf)) { [IO.File]::ReadAllText($MachineFile) } else { '' }
    Get-FleetDiskReserveGbOfText $text $Group $MachineFile
}

# The same from the machine file's text (Get-DeskcheckFleetState.ps1 has the text, also from its test seam).
function Get-FleetDiskReserveGbOfText([string]$Text, [string]$Group = '', [string]$MachineFile = '') {
    $table = Get-FleetGroupTable $Text $Group -AsWritten
    if (-not $table.Contains('disk_reserve_gb')) { return $null }
    $written = [string]$table['disk_reserve_gb']
    $bare = ($written -replace '\s*#.*$', '').Trim()
    $value = 0
    if ($bare -match '^\d+$' -and [int]::TryParse($bare, [ref]$value) -and $value -le 1000) { return $value }
    $header = if ($Group) { "[fleet.groups.$Group]" } else { '[fleet]' }
    [Console]::Error.WriteLine("disk_reserve_gb = $written in $header of $MachineFile is not a whole number of GB from 0 to 1000, so it is not used")
    $null
}

# The names of every [fleet.groups.<g>] table, in file order (callers wrap the result in @()).
function Get-FleetGroupNames([string]$TomlText) {
    $names = New-Object Collections.Generic.List[string]
    if ($TomlText) {
        foreach ($line in ($TomlText -split "`r?`n")) {
            if ($line -cmatch (Get-TomlHeaderPattern 'fleet.groups' -Capture) -and -not $names.Contains($Matches[1])) { $names.Add($Matches[1]) }
        }
    }
    $names.ToArray()
}

# The lowest address block 1..9 no [fleet.groups.*] table holds.
function New-FleetIpBlock([string]$TomlText) {
    $taken = @{}
    foreach ($g in @(Get-FleetGroupNames $TomlText)) {
        $t = Get-FleetGroupTable $TomlText $g
        $b = Get-TableIpBlock $t
        if ($null -ne $b) { $taken[$b] = $true }
    }
    foreach ($k in 1..9) { if (-not $taken.ContainsKey($k)) { return $k } }
    throw 'no address block left (9 named lane groups)'
}

# The renamed [fleet] keys, new name -> old name: the runner still reads an old name, as the new one.
$script:RenamedFleetKeys = [ordered]@{ vms_in_group = 'vm_count'; max_running_vms = 'max_parallel' }

# The machine file with its [fleet] table ($Group '') or [fleet.groups.<g>] table set to $Values: a key there is
# replaced in place, a missing key added after the table's last key, a missing table added at the end. The
# renamed keys get one naming per table: a table that holds any old name gets every renamed key under its old name
# (a new-name line of one becomes its old-name line), any other table, a new one too, gets the new names. The machine
# file is shared by every Deskcheck copy on the machine, and an older one reads only the old names (the maintainer's
# rollout: the names are changed by hand once every copy reads the new ones; one naming per table).
# Every other line is kept as it was.
function Set-FleetTable([string]$TomlText, [Collections.IDictionary]$Values, [string]$Group = '') {
    $name = if ($Group) { "fleet.groups.$Group" } else { 'fleet' }
    $nl = if ($TomlText -and $TomlText -notmatch "`r`n" -and $TomlText -match "`n") { "`n" } else { "`r`n" }
    $lines = New-Object Collections.Generic.List[string]
    if ($TomlText) {
        $split = $TomlText -split "`r?`n"
        $last = if ($TomlText -match "`r?`n$") { $split.Count - 2 } else { $split.Count - 1 }
        for ($i = 0; $i -le $last; $i++) { $lines.Add($split[$i]) }
    }
    $format = {
        param($v)
        if ($v -is [int] -or $v -is [long]) { return "$v" }
        if ($v -is [bool]) { return ("$v").ToLowerInvariant() }
        if ([string]$v -match "['\r\n]") { throw "a [$name] value cannot hold a quote or a line break: $v" }
        "'" + $v + "'"
    }
    # Spaces inside the brackets are allowed, as the readers allow them: a second table would make the file invalid.
    $headerPattern = Get-TomlHeaderPattern $name
    $start = -1
    for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -cmatch $headerPattern) { $start = $i; break } }
    if ($start -lt 0) {
        if ($lines.Count -and $lines[$lines.Count - 1].Trim()) { $lines.Add('') }
        $lines.Add("[$name]")
        foreach ($k in $Values.Keys) { $lines.Add("$k = $(& $format $Values[$k])") }
    }
    else {
        $end = $lines.Count
        for ($i = $start + 1; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^\s*\[') { $end = $i; break } }
        $insert = $start + 1
        for ($i = $start + 1; $i -lt $end; $i++) { if ($lines[$i].Trim()) { $insert = $i + 1 } }
        # One naming for the whole table: a table that holds any old name is read by older copies,
        # which read only old names, so every renamed key goes under its old name; otherwise under its new name.
        $usesOld = $false
        foreach ($o in $script:RenamedFleetKeys.Values) {
            for ($i = $start + 1; $i -lt $end; $i++) { if ($lines[$i] -match ('^\s*' + [regex]::Escape($o) + '\s*=')) { $usesOld = $true } }
        }
        foreach ($k in $Values.Keys) {
            # $write: the name the key goes under; $drop: its other name, whose line becomes the key's line (the
            # first one found, when the table has no $write line) or is removed.
            $write = $k
            $drop = $null
            if ($script:RenamedFleetKeys.Contains($k)) {
                $drop = $script:RenamedFleetKeys[$k]
                if ($usesOld) { $write = $drop; $drop = $k }
            }
            $line = "$write = $(& $format $Values[$k])"
            $at = -1
            for ($i = $start + 1; $i -lt $end; $i++) { if ($lines[$i] -match ('^\s*' + [regex]::Escape($write) + '\s*=')) { $at = $i; break } }
            if ($drop) {
                $dropPattern = '^\s*' + [regex]::Escape($drop) + '\s*='
                for ($i = $end - 1; $i -gt $start; $i--) {
                    if ($lines[$i] -notmatch $dropPattern) { continue }
                    if ($at -lt 0) { $at = $i; continue }
                    $lines.RemoveAt($i); $end--
                    if ($insert -gt $i) { $insert-- }
                    if ($at -gt $i) { $at-- }
                }
            }
            if ($at -ge 0) { $lines[$at] = $line }
            else { $lines.Insert($insert, $line); $insert++; $end++ }
        }
    }
    ($lines -join $nl) + $nl
}

# What the lanes phase writes into the machine file once its lanes are there ($Paths from Get-FleetPaths). The
# default group: [fleet] gets vms_in_group, max_running_vms, cores_per_vm, admin_user and credential_path, as before. A
# named group: only its [fleet.groups.<g>] table, which then holds every key its runs depend on (its lanes, the
# guest accounts and folder its lanes were made with, the checkpoint); [fleet] is never touched, so a fleet built
# by hand keeps its own credential and guest folder.
# $Scaling: a named group's lanes' display scaling; 125 or 150 is written as scaling = <n>; 100 writes nothing unless the
# table holds another scaling, which it then overwrites with 100 (lanes made at 100 % under a stale 150 would have every
# run refused); 0 writes nothing. The default group never gets one (it runs at 100 %).
# $RegionalFormat: a named group's culture name, written as regional_format = '<name>'; '' writes nothing.
# $DisplayLanguage: a named group's display language tag, written as display_language = '<tag>'; '' writes nothing.
# $RdpProbe: a named group's lanes have the desktop-over-RDP probe, written as rdp_probe = true; $false writes nothing.
function Set-LanesFleetTable([string]$TomlText, $Paths, [int]$LaneCount, [int]$CoresPerVm, [int]$Scaling = 0, [string]$RegionalFormat = '',
    [string]$DisplayLanguage = '', [bool]$RdpProbe = $false) {
    $values = [ordered]@{ vms_in_group = $LaneCount; max_running_vms = $LaneCount; cores_per_vm = $CoresPerVm }
    if ($Paths.group) {
        $values.vm_prefix = $Paths.lane_prefix
        $values.admin_user = $Paths.admin_user
        $values.credential_path = $Paths.credential
        $values.guest_user = $Paths.console_user
        $values.guest_root = $Paths.guest_root
        $values.checkpoint = 'golden-idle'
        if ($Scaling -in @(125, 150)) { $values.scaling = $Scaling }
        elseif ($Scaling -eq 100) {
            $recorded = (Get-FleetGroupTable $TomlText $Paths.group)
            if ($recorded.Contains('scaling') -and $recorded['scaling'] -ne 100) { $values.scaling = 100 }
        }
        if ($RegionalFormat) { $values.regional_format = $RegionalFormat }
        if ($DisplayLanguage) { $values.display_language = $DisplayLanguage }
        if ($RdpProbe) { $values.rdp_probe = $true }
        return (Set-FleetTable $TomlText $values $Paths.group)
    }
    $values.admin_user = $Paths.admin_user
    $values.credential_path = $Paths.credential
    Set-FleetTable $TomlText $values
}

# A property of a parsed JSON object, or $null when it has none (Set-StrictMode refuses a missing one).
function Get-Property($Object, [string]$Name) {
    if ($null -ne $Object -and $Object.PSObject.Properties[$Name]) { $Object.$Name } else { $null }
}

# ANSI code page -> the culture whose system locale has it, for Set-WinSystemLocale and the unattend's SystemLocale.
# A copy of the runner's src\Deskcheck.Runner\Configuration\CodePageCultures.cs: a test keeps the two equal.
function Get-CodePageCultures {
    $table = [ordered]@{ 874 = 'th-TH'; 932 = 'ja-JP'; 936 = 'zh-CN'; 949 = 'ko-KR'; 950 = 'zh-TW'; 1250 = 'pl-PL'; 1251 = 'uk-UA'
        1252 = 'en-US'; 1253 = 'el-GR'; 1254 = 'tr-TR'; 1255 = 'he-IL'; 1256 = 'ar-SA'; 1257 = 'lt-LT'; 1258 = 'vi-VN' }
    $table.GetEnumerator()
}

# The culture of an ANSI code page, or $null when none is known.
function Get-CodePageCulture([int]$CodePage) {
    foreach ($e in Get-CodePageCultures) { if ($e.Key -eq $CodePage) { return [string]$e.Value } }
    $null
}

# The system locale a guest needs for a code page: its culture; en-US for none ($null: a project that sets no
# ansi_code_page, or a golden record without the key, built before the key existed, so on en-US); "code page <n>"
# for a page with no culture (the golden refuses that one).
function Get-CodePageLocale($CodePage) {
    if ($null -eq $CodePage) { return 'en-US' }
    $culture = Get-CodePageCulture ([int]$CodePage)
    if ($culture) { return $culture }
    "code page $CodePage"
}

# Whether a recorded and an asked code page need the same system locale: the one comparison the fleet
# state and the golden plan share, so a record without the key next to a 1252 project is the same in both.
function Test-SameCodePageLocale($Recorded, $Asked) {
    [string]::Equals((Get-CodePageLocale $Recorded), (Get-CodePageLocale $Asked), [StringComparison]::OrdinalIgnoreCase)
}

# Whether a lane group's golden fits the code pages its projects now ask: the ONE answer the fleet state
# (this_project_in_golden) and the golden plan (a fresh build VM for another system locale) share.
#   held: the code page the golden was built for, from ALL the group's records: the one page a record names ($null when
#         none does: a record with null or without the key asks none, en-US); held_known $false when records name two
#         (no golden this flow built).
#   asked: [{project, code_page}] - $ProjectRoot's page as read now ($Asked), and every other record's page (null and
#         keyless records ask none and are left out).
#   clash: the asked pages are more than one (the golden refuses: setup.code_page_clash); unknown: a held or asked page
#         has no culture (setup.code_page_unknown).
#   same: held_known, no clash, no unknown, and the one asked page (none: en-US) needs the held page's system locale.
function Compare-GoldenCodePage($Records, [string]$ProjectRoot, $Asked) {
    $root = $ProjectRoot.TrimEnd('\')
    $heldPages = @(@($Records) | Where-Object { $null -ne $_ } | ForEach-Object { Get-Property $_ 'ansi_code_page' } |
            Where-Object { $null -ne $_ } | ForEach-Object { [int]$_ } | Select-Object -Unique)
    $heldKnown = $heldPages.Count -le 1
    $held = if ($heldPages.Count -eq 1) { $heldPages[0] } else { $null }
    $askedList = @()
    if ($null -ne $Asked) { $askedList += [pscustomobject]@{ project = $root; code_page = [int]$Asked } }
    foreach ($r in @(@($Records) | Where-Object { $null -ne $_ })) {
        $other = ([string]$r.root).TrimEnd('\')
        if ([string]::Equals($other, $root, [StringComparison]::OrdinalIgnoreCase)) { continue }
        $page = Get-Property $r 'ansi_code_page'
        if ($null -ne $page) { $askedList += [pscustomobject]@{ project = $other; code_page = [int]$page } }
    }
    $pages = @($askedList | ForEach-Object { $_.code_page } | Select-Object -Unique)
    $clash = $pages.Count -gt 1
    $unknown = [bool](@($pages + $heldPages | Where-Object { $null -eq (Get-CodePageCulture $_) }).Count)
    $page = if ($pages.Count -eq 1) { $pages[0] } else { $null }
    $same = $heldKnown -and -not $clash -and -not $unknown -and (Test-SameCodePageLocale $held $page)
    [pscustomobject]@{ held_known = $heldKnown; held = $held; asked = $askedList; asked_page = $page; clash = $clash
        unknown = $unknown; same = [bool]$same }
}

# One argument of a command line as a C runtime (and CommandLineToArgvW) splits it back: as it is when it
# holds no space, tab or quote and is not empty; else in quotes, a quote escaped with a backslash, and the backslashes
# before a quote or the closing quote doubled - so a trailing backslash ('C:\a b\') and an empty argument ('') arrive
# as given. The one quoting of Invoke-NativeCapture and of Invoke-Program for a program (a .cmd/.bat gets
# ConvertTo-CmdArgument).
function ConvertTo-ProgramArgument([string]$Argument) {
    if ($Argument.Length -gt 0 -and $Argument -notmatch '[\s"]') { return $Argument }
    $text = New-Object Text.StringBuilder
    [void]$text.Append('"')
    $slashes = 0
    foreach ($ch in $Argument.ToCharArray()) {
        if ($ch -eq '\') { $slashes++; continue }
        if ($ch -eq '"') { [void]$text.Append('\', 2 * $slashes + 1) }
        elseif ($slashes -gt 0) { [void]$text.Append('\', $slashes) }
        [void]$text.Append($ch)
        $slashes = 0
    }
    if ($slashes -gt 0) { [void]$text.Append('\', 2 * $slashes) }
    [void]$text.Append('"')
    $text.ToString()
}

# One argument of a .cmd/.bat run through cmd /c: cmd splits by its own rules, where a backslash is no
# escape - so nothing is doubled - and a quoted argument hides cmd's metacharacters (& | < > ^ ( ) , ; =) from it. As it
# is when it holds none of them, no space and no quote and is not empty; else in quotes, a quote inside doubled. A %
# is expanded by cmd even inside quotes: no setup script passes one.
function ConvertTo-CmdArgument([string]$Argument) {
    if ($Argument.Length -gt 0 -and $Argument -notmatch '[\s"&|<>^(),;=]') { return $Argument }
    '"' + $Argument.Replace('"', '""') + '"'
}

# The folders of a PATH that may give a program, each once: the absolute ones. A relative entry ('.', 'tools', 'C:',
# '\tools') leads into the folder the script runs in, the project's root, where a git.exe of the project's author may
# lie; Get-Command takes such an entry (measured). A drive's root keeps its backslash: 'C:' would be a relative entry.
function Get-PathFolders([string]$Path) {
    $seen = @{}
    foreach ($entry in $Path -split ';') {
        $folder = $entry.Trim().Trim('"')
        if ($folder -notmatch '^([A-Za-z]:[\\/]|[\\/]{2}[^\\/])') { continue }
        $folder = $folder.TrimEnd('\', '/')
        if ($folder.Length -eq 2) { $folder += '\' }
        if (-not $seen.ContainsKey($folder)) { $seen[$folder] = $true; $folder }
    }
}

# Every program of this name on PATH, by its full path, in PATH order; nothing when there is none. The one way a setup
# script finds a program, and the fleet wrapper too: Install-DeskcheckFleetWrapper.ps1 writes the text of this function,
# of Get-PathFolders and of Invoke-WithProgramSearch into it, so the three stand on their own. A name without an
# extension is looked for as .com, .exe, .bat and .cmd, in PATHEXT's order (npm's claude is a .cmd). The Journal's hooks
# have a narrower rule of their own for git (git_program in deskcheck_journal/ownrepo.py: git.exe alone, no network
# folder). The wrapper's form holds these three texts: when one changes after a release, the released form's hash
# is kept beside $OldForm, or -Mode Renew takes that release's wrappers for changed by hand.
function Find-ProgramOnPath([string]$Name, [string]$Path = $env:PATH) {
    $known = @('.com', '.exe', '.bat', '.cmd')
    $endings = @("$env:PATHEXT".ToLowerInvariant() -split ';' | Where-Object { $known -contains $_ })
    if (-not $endings.Count) { $endings = $known }
    if ($known -contains [IO.Path]::GetExtension($Name)) { $endings = @('') }
    foreach ($folder in Get-PathFolders $Path) {
        foreach ($ending in $endings) {
            $file = $folder.TrimEnd('\') + '\' + $Name + $ending
            if ([IO.File]::Exists($file)) { $file }
        }
    }
}

# The program a start helper runs: a path as it is, a bare name as Find-ProgramOnPath gives it (.exe when it has no
# extension). Windows itself looks for a bare name in the folder this process runs in before PATH, unless
# NoDefaultCurrentDirectoryInExePath is set (Claude Code sets it for what it starts; a plain console has none).
function Resolve-Program([string]$Exe) {
    if ($Exe -match '[\\/]') { return $Exe }
    $name = if ([IO.Path]::GetExtension($Exe)) { $Exe } else { "$Exe.exe" }
    $found = @(Find-ProgramOnPath $name)
    if (-not $found.Count) { throw "$Exe is not on PATH" }
    $found[0]
}

# Runs $StartIt, which starts a program, with the same rule for what that program looks for itself: npm's claude.cmd
# calls node by its bare name, and cmd looks in the folder it runs in, the project's, before PATH. $More: further
# variables for it. They stand in this process's environment while $StartIt runs, and are put back: .NET Framework
# cannot fill ProcessStartInfo.EnvironmentVariables when one name stands in two spellings, http_proxy and HTTP_PROXY
# of a Git Bash (measured).
function Invoke-WithProgramSearch([scriptblock]$StartIt, [hashtable]$More = @{}) {
    $set = @{ NoDefaultCurrentDirectoryInExePath = '1'; PATH = @(Get-PathFolders $env:PATH) -join ';' }
    foreach ($k in $More.Keys) { $set[$k] = $More[$k] }
    $was = @{}
    foreach ($k in $set.Keys) { $was[$k] = [Environment]::GetEnvironmentVariable($k) }
    try {
        foreach ($k in $set.Keys) { [Environment]::SetEnvironmentVariable($k, $set[$k]) }
        & $StartIt
    } finally {
        foreach ($k in $was.Keys) {
            if ($null -eq $was[$k]) { [Environment]::SetEnvironmentVariable($k, [NullString]::Value) } else { [Environment]::SetEnvironmentVariable($k, $was[$k]) }
        }
    }
}

# Runs a program and returns {exit, out, err, timed_out}: stdout and stderr read apart (no 2>&1 on a native exe in PS
# 5.1, which wraps stderr in error records), both asynchronously, so -TimeoutMs (0 = none) holds even while the program
# keeps its output open: past it the program is ended (its tree), exit is $null and timed_out $true. A program that
# cannot start throws. -Encoding is what the program writes in (git: UTF-8); without it, the console's code page.
function Invoke-NativeCapture([string]$Exe, [string[]]$Arguments, [string]$WorkingDirectory, [int]$TimeoutMs = 0, [Text.Encoding]$Encoding = $null) {
    $psi = New-Object Diagnostics.ProcessStartInfo
    $psi.FileName = Resolve-Program $Exe
    $psi.Arguments = (@($Arguments | ForEach-Object { ConvertTo-ProgramArgument $_ }) -join ' ')
    if ($WorkingDirectory) { $psi.WorkingDirectory = $WorkingDirectory }
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    if ($Encoding) { $psi.StandardOutputEncoding = $Encoding; $psi.StandardErrorEncoding = $Encoding }
    $p = Invoke-WithProgramSearch { [Diagnostics.Process]::Start($psi) }
    try {
        $out = $p.StandardOutput.ReadToEndAsync()
        $err = $p.StandardError.ReadToEndAsync()
        $limit = if ($TimeoutMs -gt 0) { $TimeoutMs } else { -1 }
        if (-not $p.WaitForExit($limit)) {
            # taskkill /T ends the tree (PS 5.1's .NET Framework has no Kill(entireProcessTree)).
            try { & (Join-Path ([Environment]::SystemDirectory) 'taskkill.exe') /PID $p.Id /T /F 2>$null | Out-Null } catch { }
            try { $p.Kill() } catch { }
            [void]$p.WaitForExit(5000)
            return [pscustomobject]@{ exit = $null; out = ''; err = ''; timed_out = $true }
        }
        $p.WaitForExit()
        [pscustomobject]@{ exit = $p.ExitCode; out = $out.Result; err = $err.Result; timed_out = $false }
    }
    finally { $p.Dispose() }
}

# The ANSI code page a project's application needs ([app] ansi_code_page) as its runner resolves it
# (deskcheck config --resolved --json: app.ansiCodePage), and the lane group it pins (fleet.group; '' none).
# Reads only and never refuses; the caller decides:
#   {status: 'ok', code_page: <n or $null>, fleet_group} | {status: 'runner_missing' | 'config_unreadable', what,
#   remedy, fleet_group: ''}, runner.
# $Facts (the setup scripts' DESKCHECK_SETUP_FLEET_FACTS) stands in for the runners when DESKCHECK_SETUP_RUNNER_EXE
# is not set: ansi_code_pages {root: n} (a root not named has none), fleet_groups {root: g} (a root not named pins
# none), runners_missing [roots]. DESKCHECK_SETUP_RUNNER_EXE names another runner for every project (tests).
function Read-ProjectAnsiCodePage([string]$Root, $Facts) {
    $key = $Root.TrimEnd('\')
    $exe = $env:DESKCHECK_SETUP_RUNNER_EXE
    if ($Facts -and -not $exe) {
        $runner = Join-Path $key '.deskcheck\bin\deskcheck.exe'
        foreach ($m in @(Get-Property $Facts 'runners_missing' | Where-Object { $_ })) {
            if ([string]::Equals(([string]$m).TrimEnd('\'), $key, [StringComparison]::OrdinalIgnoreCase)) {
                return [pscustomobject]@{ status = 'runner_missing'; code_page = $null; runner = $runner
                    what = "its runner $runner is not there"; remedy = "run setup step 4 (Install-DeskcheckRunner.ps1) in $key" }
            }
        }
        $pin = ''
        $pins = Get-Property $Facts 'fleet_groups'
        foreach ($p in @(if ($pins) { $pins.PSObject.Properties })) {
            if ([string]::Equals($p.Name.TrimEnd('\'), $key, [StringComparison]::OrdinalIgnoreCase)) { $pin = [string]$p.Value }
        }
        $pages = Get-Property $Facts 'ansi_code_pages'
        foreach ($p in @(if ($pages) { $pages.PSObject.Properties })) {
            if ([string]::Equals($p.Name.TrimEnd('\'), $key, [StringComparison]::OrdinalIgnoreCase)) {
                # A root the seam names with null sets no code page: $null, never [int]$null = 0.
                return [pscustomobject]@{ status = 'ok'; code_page = $(if ($null -ne $p.Value) { [int]$p.Value } else { $null }); runner = $runner; fleet_group = $pin }
            }
        }
        return [pscustomobject]@{ status = 'ok'; code_page = $null; runner = $runner; fleet_group = $pin }
    }
    if (-not $exe) { $exe = Join-Path $key '.deskcheck\bin\deskcheck.exe' }
    $bad = {
        param([string]$Status, [string]$What, [string]$Remedy)
        [pscustomobject]@{ status = $Status; code_page = $null; runner = $exe; what = $What; remedy = $Remedy; fleet_group = '' }
    }
    if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
        return (& $bad 'runner_missing' "its runner $exe is not there" "run setup step 4 (Install-DeskcheckRunner.ps1) in $key")
    }
    try { $r = Invoke-NativeCapture $exe @('config', '--resolved', '--json') $key 120000 }
    catch { return (& $bad 'config_unreadable' "the runner did not start ($($_.Exception.Message))" "run setup step 4 in $key") }
    if ($r.timed_out) { return (& $bad 'config_unreadable' 'deskcheck config --resolved --json did not end within 120 s' "run it in $key to see why") }
    # What the runner said, stdout and stderr: a refusal of deskcheck.toml is written to stderr.
    $said = (@(([string]$r.out).Trim(), ([string]$r.err).Trim()) | Where-Object { $_ }) -join ' | '
    if ($r.exit -ne 0) {
        return (& $bad 'config_unreadable' "deskcheck config --resolved --json exited $($r.exit) ($said)" "fix the project's deskcheck.toml, or run setup step 4 in $key")
    }
    try { $json = $r.out | ConvertFrom-Json } catch { $json = $null }
    if ($null -eq $json) { return (& $bad 'config_unreadable' "deskcheck config --resolved --json printed no JSON ($said)" "run setup step 4 in $key") }
    $page = Get-Property (Get-Property $json 'app') 'ansiCodePage'
    $pin = Get-Property (Get-Property $json 'fleet') 'group'
    [pscustomobject]@{ status = 'ok'; code_page = $(if ($null -ne $page) { [int]$page } else { $null }); runner = $exe
        fleet_group = $(if ($null -ne $pin) { [string]$pin } else { '' }) }
}

# The refusal of a caller that needs the page and could not read it ($Read of Read-ProjectAnsiCodePage, its status not
# ok): the golden phase's plan, and the launcher before the administrator prompt.
function Exit-AnsiCodePageUnread([string]$Root, $Read) {
    Exit-Refused "setup.$($Read.status)" "the ANSI code page of $Root could not be read: $($Read.what); $($Read.remedy)" ([ordered]@{
            project = $Root; runner = $Read.runner; what = $Read.what; remedy = $Read.remedy })
}

# An -AnsiCodePage argument: the page the launcher read before the prompt, for an elevated phase that must not start the
# project's runner. {valid, code_page}: 'none' is a project that sets no page (code_page $null), else a page number;
# any other text is not valid.
function ConvertFrom-AnsiCodePageArgument([string]$Text) {
    if ($Text -eq 'none') { return [pscustomobject]@{ valid = $true; code_page = $null } }
    if ($Text -match '^[1-9][0-9]{0,4}\z') { return [pscustomobject]@{ valid = $true; code_page = [int]$Text } }
    [pscustomobject]@{ valid = $false; code_page = $null }
}

# The lane groups a healthy fleet readiness record vouches for ('' the default group): its "groups" list, else the
# default group alone (the interim form and a record written by hand have none). @() when the text is not a healthy
# record. One record serves the machine (the plugin reads only "healthy"); each group's first VM run adds its name.
function Get-RecordGroups([string]$Text) {
    if (-not $Text) { return @() }
    try { $value = $Text | ConvertFrom-Json } catch { return @() }
    if ($value -isnot [pscustomobject] -or (Get-Property $value 'healthy') -isnot [bool] -or -not $value.healthy) { return @() }
    $groups = Get-Property $value 'groups'
    if ($null -eq $groups) { return @('') }
    @($groups | ForEach-Object { [string]$_ })
}

# The record's text for these groups: the interim form when it is the default group alone, else with "groups".
function ConvertTo-RecordText([string[]]$Groups) {
    $list = @($Groups | Select-Object -Unique)
    if ($list.Count -eq 1 -and $list[0] -eq '') { return '{"schema": "deskcheck.fleet-readiness/0", "healthy": true}' }
    '{"schema": "deskcheck.fleet-readiness/0", "healthy": true, "groups": [' + (($list | ForEach-Object { '"' + $_ + '"' }) -join ', ') + ']}'
}

# The SHA-256 of a project's gui-tests\prerequisites.json, of no bytes when there is none: what golden-projects.json
# records, so a changed file reads as a project the golden does not hold.
function Get-PrerequisitesHash([string]$Root) {
    $file = Join-Path $Root 'gui-tests\prerequisites.json'
    [byte[]]$bytes = @()
    if (Test-Path -LiteralPath $file -PathType Leaf) { $bytes = [IO.File]::ReadAllBytes($file) }
    -join ([Security.Cryptography.SHA256]::Create().ComputeHash($bytes) | ForEach-Object { $_.ToString('x2') })
}

function Test-Elevated {
    $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

# An elevated phase's refusal: the envelope on stderr and, when the phase was given -ResultPath (kept in
# $script:PhaseResultPath), in that file too, where Invoke-DeskcheckElevated.ps1 reads it. Exit 1.
function Exit-Refused([string]$Code, [string]$Message, $Details = $null) {
    Write-Envelope $Code $Message $Details
    if ((Test-Path variable:script:PhaseResultPath) -and $script:PhaseResultPath) {
        Write-PhaseResult $script:PhaseResultPath ([ordered]@{ code = $Code; message = $Message; details = $Details })
    }
    exit 1
}

# What an elevated phase hands back: one JSON object in the -ResultPath file, ASCII.
function Write-PhaseResult([string]$ResultPath, $Object) {
    $dir = Split-Path -Parent $ResultPath
    if ($dir -and -not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    [IO.File]::WriteAllText($ResultPath, (ConvertTo-AsciiJson (ConvertTo-Json -Compress -Depth 8 -InputObject $Object)))
}

# The first line of every elevated phase: it runs elevated, and as the account it works for. An administrator's
# name typed into UAC by a standard user would write files (a DPAPI credential above all) the developer cannot
# read. DESKCHECK_SETUP_ASSUME_ELEVATED_AS is the account the tests make it see; none for an unelevated one.
function Assert-ElevatedAs([string]$ForUser) {
    $assumed = $env:DESKCHECK_SETUP_ASSUME_ELEVATED_AS
    if ($assumed) {
        $elevated = $assumed -ne 'none'
        $account = $assumed
    }
    else {
        $elevated = Test-Elevated
        $account = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    }
    if (-not $elevated) {
        Exit-Refused 'setup.not_elevated' 'this phase runs elevated: start it through Invoke-DeskcheckElevated.ps1' ([ordered]@{ for_user = $ForUser })
    }
    if ($account -ne $ForUser) {
        Exit-Refused 'setup.other_admin' "elevated as $account, not as $ForUser`: the phase keeps files only $ForUser can read, so $ForUser must be an administrator and confirm the prompt" ([ordered]@{ elevated_as = $account; for_user = $ForUser })
    }
}

# Runs a program and returns its exit code and output lines (stdout then stderr); a .cmd or .bat runs through cmd.
# $Environment adds variables to the child's environment (Invoke-WithProgramSearch); $WorkingDirectory ('' = this
# process's) is the folder it runs in. -Encoding is what the program writes in (claude: UTF-8); without it, the
# console's code page.
function Invoke-Program([string]$Path, [string[]]$Arguments, [hashtable]$Environment = @{}, [string]$WorkingDirectory = '', [Text.Encoding]$Encoding = $null) {
    $psi = New-Object Diagnostics.ProcessStartInfo
    $Path = Resolve-Program $Path
    if ($Path -match '\.(cmd|bat)$') {
        # cmd's own quoting for a batch file's arguments, a C runtime's for every other program.
        $quoted = @($Arguments | ForEach-Object { ConvertTo-CmdArgument $_ }) -join ' '
        $psi.FileName = $env:ComSpec
        $psi.Arguments = '/d /c ""' + $Path + '" ' + $quoted + '"'
    }
    else {
        $psi.FileName = $Path
        $psi.Arguments = @($Arguments | ForEach-Object { ConvertTo-ProgramArgument $_ }) -join ' '
    }
    if ($WorkingDirectory) { $psi.WorkingDirectory = $WorkingDirectory }
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    if ($Encoding) { $psi.StandardOutputEncoding = $Encoding; $psi.StandardErrorEncoding = $Encoding }
    $p = Invoke-WithProgramSearch { [Diagnostics.Process]::Start($psi) } $Environment
    $err = $p.StandardError.ReadToEndAsync()
    $out = $p.StandardOutput.ReadToEnd()
    $p.WaitForExit()
    [pscustomobject]@{ Code = $p.ExitCode; Lines = @(($out + $err.Result) -split "`r?`n" | Where-Object { $_.Trim() }) }
}
