<#
.SYNOPSIS
  Installs the Deskcheck release archive deskcheck-<version>.zip - the runner, the fleet module and every adapter - to
  %LOCALAPPDATA%\Deskcheck\releases\<version>, after saying whether it is already there. Exit 0 shown or installed;
  1 refused; 2 usage.

.DESCRIPTION
  The version is -Version, else the version in the name of -Archive (deskcheck-<version>.zip), else the plugin's own
  (.claude-plugin\plugin.json). The releases root is DESKCHECK_RELEASES when set (the tests' seam), else
  %LOCALAPPDATA%\Deskcheck\releases. A release is installed when <root>\deskcheck-release.json names the version and
  <root>\runner\deskcheck.exe exists; with -Archive, also only when it names the commit the archive's marker names
  and <root>\installed-from.sha256 records that archive's hash (every build before a release has one version: a
  rebuilt archive of it replaces the folder, as an install does).
  Without -Archive, also only when the published <zip>.sha256 names the hash the release recorded in
  <root>\installed-from.sha256 (a local build of the version is replaced by the published archive, and so is a release
  that recorded none, such as one unpacked by hand: nothing tells which build it is); when that .sha256 cannot be
  read, the release stays, and so does, with no -Version either, a release that is itself the folder Claude Code has as
  the plugin's marketplace ("from" below): it is the source. An install also makes <root>\inuse, the folder the
  fleet wrappers' leases go into.

  -Mode Show (the default) prints one JSON object (schema deskcheck.release-install/1) and changes nothing:
    {"schema", "status": "installed"|"install"|"clone", "version", "root", "source": <url, archive path or folder>,
     "sha256": null}
  "clone": the plugin comes from a Deskcheck clone - it runs inside one, or Claude Code installed it into its plugin
  cache from a marketplace whose directory source is a clone (known_marketplaces.json) - neither -Archive nor
  -Version is given, and the current folder lies inside that clone or no release of the plugin's version is
  installed; root is the clone, source null, and -Mode Write installs nothing either.
  "from": the folder, present only when the release comes from an unpacked release folder: the plugin's version,
  no -Archive, no -Version, and the release folder the plugin is read from in place (<folder>\skills\claude, as
  Claude Code 2.1.332 runs a directory marketplace's plugin) or the folder Claude Code has as the plugin's
  marketplace (a directory source) holds a release of that version (Find-MarketplaceRelease). Then source is the folder, nothing is downloaded, and the status
  is installed when the installed release has the folder marker's commit, else install; Write copies the archive's own top-level entries
  of the folder to <root> (Get-ReleaseEntries: nothing else that shares the folder; never runs it in
  place), checks the marker and runner as for an archive, and records folder:<the marker's SHA-256> in
  installed-from.sha256, which no published hash equals: the published archive of the version replaces it, as it
  replaces a local build. A copy that fails midway is refused setup.archive_mismatch (what folder) and leaves
  no .new folder and no <root>. A marker of schema deskcheck.release/2 lists every file of the archive but itself with
  its SHA-256 ("files"): each listed file of the copy is checked before anything is replaced, and "sha256" says
  "files checked (<n>)"; a listed file missing or different is refused setup.archive_mismatch (what folder, the first
  five named, "<path> (missing)" or "<path> (differs)"). A file of the folder the marker does not list is not checked
  (only Get-ReleaseEntries' names are copied at all). A deskcheck.release/1 marker lists none: "not checked".
  -Mode Write does nothing more when the release is installed. Otherwise it takes the archive:
    -Archive <zip>   a local file. Its <zip>.sha256 beside it is always checked. With no <zip>.sha256 beside it the
                     archive is refused, setup.archive_unchecked (details.archive, details.expected: the .sha256 path
                     looked for), before anything is changed and in -Mode Show too, as /deskcheck:update refuses it; -NoChecksum installs
                     it then all the same, and sha256 is "not checked" (the developer's own build). A .sha256 that is
                     there is checked with -NoChecksum too.
    else             <BaseUrl>/deskcheck-<version>.zip and <BaseUrl>/deskcheck-<version>.zip.sha256, downloaded; the
                     hash is always checked. BaseUrl defaults to
                     https://github.com/Deskcheck/claude-plugin/releases/download/v<version>; a folder path is read as files.
  It unpacks into a temporary folder beside the target, checks the marker's version, then moves the folder into place
  ([IO.Directory]::Move, all or nothing on one volume): a cut-off download or a full disk never leaves a half release,
  and a folder without a marker (half unpacked by hand) is replaced whole. It prints the same object, status
  installed, with "sha256" the archive's hash, "files checked (<n>)" (a folder, above) or "not checked".

  -Archive deskcheck-<v>.zip with no -Version: <v> must be the plugin's version, the one the next setup scripts look
  for; another one is refused (what plugin_version). With -Version the developer means it, and names the release with
  -DeskcheckRoot afterwards. When a parallel install of the same archive (from a folder: of the
  same commit) finished first, its folder is kept and this one dropped.

  When the archive of the plugin's own version (no -Version, no -Archive) is not published (no such file, HTTP 404),
  no release of it is installed, and the plugin comes from a Deskcheck clone (a development version is never
  published), Write prints status "clone" with that clone as root and the version asked instead, and says so on
  stderr: every later setup script falls back to the same clone. A missing .sha256 or a network fault still refuses.

  Refused: setup.download_failed (details.url, details.error); setup.archive_unchecked (-Archive with no .sha256
  beside it and no -NoChecksum; details.archive, details.expected); setup.archive_mismatch (details.what = sha256, version,
  plugin_version, zip or folder - zip also when the archive has no runner\deskcheck.exe, folder when the folder could
  not be copied, its copy has none or a file its marker lists is missing or different, checked before
  anything is replaced; details.expected, details.actual);
  setup.release_in_use (a project wrapper .deskcheck\deskcheck-fleet.ps1 holds a lease
  on the target folder - <root>\inuse\<pid>-<guid>.lock, held open while its gate runs; a lease no process holds is
  removed - or a process runs from it - its executable is under it, or its command line names it or a wrapper whose
  text names it; that a process which started this script names this script's own path does not count - or a file in
  it is held open, as an elevated runner's exe is; details.process): nothing is deleted then;
  setup.release_swap_failed (the new folder could not be moved in; the old one is moved back, details.old names it
  only when even that failed); and a usage error when neither
  LOCALAPPDATA nor DESKCHECK_RELEASES is set.

  Exit codes: 0 Show printed, or Write installed; 1 a refusal (the envelope {"code", "message", "details"} on stderr);
  2 a usage error.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Install-DeskcheckRelease.ps1 -Mode Write
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Install-DeskcheckRelease.ps1 -Mode Write -Archive "$env:USERPROFILE\Downloads\deskcheck-0.1.0.zip"
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Install-DeskcheckRelease.ps1 -Mode Write -Archive "<build>\deskcheck-0.1.0.zip" -NoChecksum
#>
param(
    # Show or Write.
    [string]$Mode = 'Show',
    # A local deskcheck-<version>.zip, instead of the download.
    [string]$Archive = '',
    # The release version; default: from -Archive's name, else the plugin's.
    [string]$Version = '',
    # Where deskcheck-<version>.zip and its .sha256 are: a URL, or a folder.
    [string]$BaseUrl = '',
    # Install an -Archive that has no .sha256 beside it, unchecked; without it such an archive is refused.
    [switch]$NoChecksum
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

# Installed: the marker names the version (and, when $Commit is given, that commit) and the runner is there; when
# $Sha is given, the release recorded $Sha as the hash of the archive it came from (none recorded: not that archive).
function Test-Installed([string]$Root, [string]$V, [string]$Commit = '', [string]$Sha = '') {
    ((Get-ReleaseVersion $Root) -eq $V) -and (Test-ReleaseRunner $Root) -and
    (-not $Commit -or (Get-ReleaseCommit $Root) -eq $Commit) -and
    (-not $Sha -or (Get-InstalledHash $Root) -eq $Sha)
}

# The hash of the archive a release was installed from (<root>\installed-from.sha256, written by this script), or ''.
# A folder install records folder:<the marker's SHA-256>: no published hash equals it, so the published
# archive of the version replaces a release copied from a folder, as it replaces a local build.
function Get-InstalledHash([string]$Root) {
    $file = Join-Path $Root 'installed-from.sha256'
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { return '' }
    try {
        if ([IO.File]::ReadAllText($file) -match '^\s*(folder:[0-9a-f]{64})\b') { return $Matches[1] }
        Read-HashFile $file
    } catch { '' }
}

# The hash the published <BaseUrl>/<zip>.sha256 names, or '' when it cannot be read (offline, not published yet):
# then the installed release stays as it is.
function Get-PublishedHash([string]$Name) {
    $tmp = [IO.Path]::GetTempFileName()
    try {
        if (Test-Path -LiteralPath $BaseUrl -PathType Container) {
            $from = Join-Path $BaseUrl $Name
            if (-not (Test-Path -LiteralPath $from -PathType Leaf)) { return '' }
            return Read-HashFile $from
        }
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest -Uri ($BaseUrl.TrimEnd('/') + '/' + $Name) -OutFile $tmp -UseBasicParsing -TimeoutSec 30
        Read-HashFile $tmp
    } catch { '' } finally { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
}

# The commit the marker inside a zip names, or '' (no marker in it, none named, or no readable zip).
function Get-ArchiveCommit([string]$Zip) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $z = $null
    try {
        $z = [IO.Compression.ZipFile]::OpenRead($Zip)
        $entry = @($z.Entries | Where-Object { $_.FullName.Replace('\', '/') -eq 'deskcheck-release.json' })
        if ($entry.Count -eq 0) { return '' }
        $reader = New-Object IO.StreamReader($entry[0].Open())
        try { $text = $reader.ReadToEnd() } finally { $reader.Dispose() }
        Get-ReleaseCommitOf $text
    } catch { '' } finally { if ($z) { $z.Dispose() } }
}

function Write-State([string]$Status, [string]$Sha) {
    $state = [ordered]@{
        schema  = 'deskcheck.release-install/1'
        status  = $Status
        version = $Version
        root    = $root
        source  = $source
        sha256  = if ($Sha) { $Sha } else { $null }
    }
    if ($script:folder) { $state.Insert(5, 'from', $script:folder) }
    [Console]::Out.Write((ConvertTo-AsciiJson (ConvertTo-Json -InputObject $state)) + "`n")
}

# The processes that run from $Dir: their executable is under it (a runner), or their command line names it (a fleet
# script run by powershell.exe). Their names, or none; this process is never one.
# A gate started through a project's wrapper (.deskcheck\deskcheck-fleet.ps1) names only the wrapper: the wrapper's
# text names the release folder, so it counts too. An elevated process seen from a non-elevated install shows no
# path and no command line; its runner holds its exe open, so the move aside fails and is reported as in use.
function Get-ProcessesUnder([string]$Dir) {
    $base = $Dir.TrimEnd('\')
    $prefix = $base + '\'
    $named = '(?i)' + [regex]::Escape($base) + '(\\|"|''|\s|$)'
    $wrappers = @{}
    $all = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)
    $starters = Get-Starters $all
    # The path of this script as a command line writes it, with either slash.
    $self = '(?i)' + ([regex]::Escape($PSCommandPath) -replace '\\\\', '[\\/]')
    @($all | Where-Object {
            $line = [string]$_.CommandLine
            if ($starters.ContainsKey([int]$_.ProcessId)) { $line = $line -replace $self, '' }
            $_.ProcessId -ne $PID -and (
                ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) -or
                ($line -and $line -match $named) -or
                ($line -and (Test-WrapperNames $line $named $wrappers))) } |
        ForEach-Object { "$($_.Name) (pid $($_.ProcessId))" })
}

# The processes that started this one, up to the first that is gone, by id. The shell of a plugin loaded in place from the
# release this replaces names this script, and so the folder: that alone is no use of it.
function Get-Starters([object[]]$All) {
    $byId = @{}
    foreach ($p in $All) { $byId[[int]$p.ProcessId] = $p }
    $found = @{}
    $child = $byId[$PID]
    while ($child) {
        $parent = $byId[[int]$child.ParentProcessId]
        # An id is given again after its process ended: a parent is never younger than its child.
        if (-not $parent -or $found.ContainsKey([int]$parent.ProcessId) -or $parent.CreationDate -gt $child.CreationDate) { break }
        $found[[int]$parent.ProcessId] = $true
        $child = $parent
    }
    $found
}

# Whether a command line runs a project wrapper (...\.deskcheck\deskcheck-fleet.ps1) whose text names the folder.
function Test-WrapperNames([string]$CommandLine, [string]$Named, [hashtable]$Seen) {
    # A path starts a word or follows a quote and never runs over another drive letter: in an unquoted
    # "C:\...\powershell.exe -File C:\proj\.deskcheck\deskcheck-fleet.ps1" only the second path is the wrapper.
    foreach ($m in [regex]::Matches($CommandLine, '(?i)(?<=^|[\s"''])[A-Za-z]:\\(?:(?![A-Za-z]:\\)[^"''\r\n])*?\\\.deskcheck\\deskcheck-fleet\.ps1')) {
        $path = $m.Value
        if (-not $Seen.ContainsKey($path)) {
            $text = ''
            try { $text = [IO.File]::ReadAllText($path) } catch { $text = '' }
            $Seen[$path] = [bool]($text -match $Named)
        }
        if ($Seen[$path]) { return $true }
    }
    $false
}

# The fleet wrappers that hold a lease on $Dir: <Dir>\inuse\<pid>-<guid>.lock, each held open with no sharing by a
# running project wrapper (.deskcheck\deskcheck-fleet.ps1) for as long as its gate runs. A lease this process can
# delete is held by none (a wrapper killed before its file was closed): it is removed and does not count.
function Get-LeasesOn([string]$Dir) {
    $folder = Join-Path $Dir 'inuse'
    if (-not (Test-Path -LiteralPath $folder -PathType Container)) { return @() }
    $held = @()
    foreach ($f in @(Get-ChildItem -LiteralPath $folder -Filter '*.lock' -File -Force -ErrorAction SilentlyContinue)) {
        try { [IO.File]::Delete($f.FullName) }
        catch {
            $owner = if ($f.Name -match '^(\d+)-') { "pid $($Matches[1])" } else { 'pid unknown' }
            $held += "a fleet wrapper's lease ($owner, $($f.Name))"
        }
    }
    $held
}

# Whatever runs from $Dir: the wrappers' leases first, then the processes.
function Get-UsersOf([string]$Dir) { @(Get-LeasesOn $Dir) + @(Get-ProcessesUnder $Dir) }

function Exit-InUse([string]$Root, [string[]]$Running) {
    Exit-Refused 'setup.release_in_use' "$Root is in use by $($Running -join ', '); stop it, then run this again" ([ordered]@{ root = $Root; process = ($Running -join ', ') })
}

function Get-Sha256([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }

# The hash a .sha256 file names: its first 64-hex word.
function Read-HashFile([string]$Path) {
    $text = [IO.File]::ReadAllText($Path)
    if ($text -match '^\s*([0-9a-fA-F]{64})\b') { return $Matches[1].ToLowerInvariant() }
    ''
}

# A failed download refuses with setup.download_failed - unless the archive itself is not published ($NotFound: no
# such file, HTTP 404), the version is the plugin's own (neither -Version nor -Archive named), no release of it is
# installed, and the plugin comes from a Deskcheck clone (Find-PluginClone): a development version is never published, and every later
# setup script falls back to that clone (Find-DeskcheckSource), so setup goes on with it, said on stderr.
# A missing .sha256, a network fault or an installed release still refuse. The version stays the one asked.
function Exit-DownloadFailed([string]$Message, $Details, [bool]$NotFound = $false) {
    if ($NotFound -and $script:PluginVersionAsked -and -not (Find-InstalledRelease)) {
        $clone = Find-PluginClone
        if ($clone) {
            [Console]::Error.WriteLine("release $Version could not be downloaded ($Message); using the clone $clone")
            $script:root = $clone
            $script:source = $null
            Write-State 'clone' ''
            exit 0
        }
    }
    Exit-Refused 'setup.download_failed' $Message $Details
}

# Copies or downloads <BaseUrl>/<Name> to $To; refuses with setup.download_failed.
function Get-Remote([string]$Name, [string]$To) {
    if (Test-Path -LiteralPath $BaseUrl -PathType Container) {
        $from = Join-Path $BaseUrl $Name
        if (-not (Test-Path -LiteralPath $from -PathType Leaf)) {
            Exit-DownloadFailed "no $Name in $BaseUrl" ([ordered]@{ url = $from; error = 'not found' }) ($Name -eq $zipName)
        }
        Copy-Item -LiteralPath $from -Destination $To
        return
    }
    $url = $BaseUrl.TrimEnd('/') + '/' + $Name
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest -Uri $url -OutFile $To -UseBasicParsing -TimeoutSec 600
    } catch {
        $status = 0
        try { $status = [int]$_.Exception.Response.StatusCode } catch { $status = 0 }
        Exit-DownloadFailed "the download of $url failed: $($_.Exception.Message)" ([ordered]@{ url = $url; error = $_.Exception.Message }) (($Name -eq $zipName) -and $status -eq 404)
    }
}

# --- usage --------------------------------------------------------------------------------------------------
if ($args.Count -gt 0) { Exit-Usage "unknown parameter or argument: $($args -join ' ')" }
$modes = @('Show', 'Write')
$Mode = @($modes | Where-Object { $_ -eq $Mode })[0]
if (-not $Mode) { Exit-Usage "unknown mode; the modes are $($modes -join ', ')" }
$script:folder = ''
# A plugin that runs from a Deskcheck clone, run from a folder inside that clone (Deskcheck's own development), takes
# the clone as its source: nothing to install, unless an archive or a version is named on purpose. From any other
# folder the release is installed, as the project there takes it.
if (-not $Archive -and -not $Version -and (Find-CloneForProject '')) {
    $clone = Find-DeskcheckSource ''
    $Version = $clone.version
    $root = $clone.root
    $source = $null
    Write-State 'clone' ''
    exit 0
}
if ($Archive) {
    if (-not (Test-Path -LiteralPath $Archive -PathType Leaf)) { Exit-Usage "-Archive is not a file: $Archive" }
    $Archive = (Resolve-Path -LiteralPath $Archive).ProviderPath
    if (-not $Version -and (Split-Path -Leaf $Archive) -match '^deskcheck-(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)\.zip$') {
        # The next setup scripts look for the plugin's version: an archive of another one needs -Version, said on purpose.
        $named = $Matches[1]
        $plugin = Get-PluginVersion
        if ($plugin -and $named -ne $plugin) {
            Exit-Refused 'setup.archive_mismatch' "$Archive is release $named, the plugin is ${plugin}: the setup scripts look for $plugin. Pass -Version $named to install it anyway, then name it with -DeskcheckRoot" ([ordered]@{ what = 'plugin_version'; expected = $plugin; actual = $named })
        }
        $Version = $named
    }
}
$script:PluginVersionAsked = -not $Version -and -not $Archive
if (-not $Version) { $Version = Get-PluginVersion }
if (-not $Version) { Exit-Usage 'no version: pass -Version (the plugin names none)' }
if ($Version -notmatch '^\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?$') { Exit-Usage "-Version is no version: $Version" }
if (-not $BaseUrl) { $BaseUrl = "https://github.com/Deskcheck/claude-plugin/releases/download/v$Version" }

$releases = Get-ReleasesRoot
if (-not $releases) { Exit-Usage 'neither LOCALAPPDATA nor DESKCHECK_RELEASES is set: set DESKCHECK_RELEASES to the folder for Deskcheck releases' }
$root = Join-Path $releases $Version
$zipName = "deskcheck-$Version.zip"
$source = if ($Archive) { $Archive } elseif (Test-Path -LiteralPath $BaseUrl -PathType Container) { Join-Path $BaseUrl $zipName } else { $BaseUrl.TrimEnd('/') + '/' + $zipName }

# The plugin's own version, with no release of it installed, from a plugin that comes from a Deskcheck clone (it runs
# in one, or the plugin cache holds it from a clone's marketplace, Find-PluginClone): that clone
# is the source (Get-DeskcheckSourceKind says the same), so nothing is downloaded - no network call, Show or Write.
if ($script:PluginVersionAsked -and -not (Find-InstalledRelease)) {
    $pluginClone = Find-PluginClone
    if ($pluginClone) {
        [Console]::Error.WriteLine("release $Version is not installed; using the clone $pluginClone")
        # The state keeps the version asked (the plugin's); the line says which version the clone is.
        Write-CloneVersionWarning $pluginClone (Get-CloneVersionOf $pluginClone)
        $root = $pluginClone
        $source = $null
        Write-State 'clone' ''
        exit 0
    }
}
# An archive is installed only when its marker's commit is the installed one and the release recorded that archive's
# hash: every build before a release has one version, so a rebuilt archive of it replaces the folder. The published
# archive is installed only when its .sha256 names the hash the release recorded: a local build of the version
# (another commit) is replaced by it, and so is a release with no recorded hash.
# The plugin's own version, when the folder Claude Code has as the plugin's marketplace is an unpacked release of it:
# the release is taken from that folder, with no download; the commit in its marker is the one to match.
if ($script:PluginVersionAsked) { $script:folder = Find-MarketplaceRelease }
if ($script:folder) { $source = $script:folder }
$wantCommit = if ($script:folder) { Get-ReleaseCommit $script:folder } elseif ($Archive) { Get-ArchiveCommit $Archive } else { '' }
$wantSha = ''
if (-not $Archive -and -not $script:folder -and (Test-Installed $root $Version)) { $wantSha = Get-PublishedHash "$zipName.sha256" }
if ($Archive -and (Test-Installed $root $Version $wantCommit)) { $wantSha = Get-Sha256 $Archive }
if (Test-Installed $root $Version $wantCommit $wantSha) { Write-State 'installed' ''; exit 0 }
# A local archive is checked against the .sha256 beside it; with none there it is refused before anything is
# changed, unless the developer passes -NoChecksum for an archive of their own. Show refuses it too, so setup does
# not ask about an install that Write would refuse.
if ($Archive -and -not $script:folder -and -not $NoChecksum -and -not (Test-Path -LiteralPath "$Archive.sha256" -PathType Leaf)) {
    Exit-Refused 'setup.archive_unchecked' "$Archive has no .sha256 beside it (looked for $Archive.sha256), so its hash cannot be checked; put the release's .sha256 beside it as $(Split-Path -Leaf "$Archive.sha256"), or pass -NoChecksum to install it unchecked; nothing was changed" ([ordered]@{ archive = $Archive; expected = "$Archive.sha256" })
}
if ($Mode -eq 'Show') { Write-State 'install' ''; exit 0 }

# --- Write ----------------------------------------------------------------------------------------------------
if (Test-Path -LiteralPath $root) {
    $running = @(Get-UsersOf $root)
    if ($running.Count -gt 0) { Exit-InUse $root $running }
}
New-Item -ItemType Directory -Force -Path $releases | Out-Null
$tag = [guid]::NewGuid().ToString('N').Substring(0, 8)
$dl = Join-Path $releases ".dl-$tag"
$new = Join-Path $releases ".new-$tag"
$old = Join-Path $releases ".old-$tag"
try {
    New-Item -ItemType Directory -Force -Path $dl | Out-Null
    $zip = Join-Path $dl $zipName
    $sha = 'not checked'
    if ($script:folder) {
        # Copy the unpacked release; the marker, runner, lease and swap checks below are the archive's. A copy
        # that fails midway (a file held open) leaves nothing: the finally removes $new, the target is never touched.
        try {
            New-Item -ItemType Directory -Force -Path $new | Out-Null
            # Only the archive's own top-level names (Get-ReleaseEntries): an archive unpacked "here" into
            # Downloads shares the folder with the user's files, and a volume root (E:\) has 'System Volume
            # Information' and '$RECYCLE.BIN'; none of them is copied. A missing marker or runner is refused below.
            foreach ($name in Get-ReleaseEntries) {
                $from = Join-Path $script:folder $name
                if (Test-Path -LiteralPath $from) { Copy-Item -LiteralPath $from -Destination $new -Recurse -Force -ErrorAction Stop }
            }
        }
        catch { Exit-Refused 'setup.archive_mismatch' "$source could not be copied: $($_.Exception.Message)" ([ordered]@{ what = 'folder'; expected = 'a readable release folder'; actual = $_.Exception.Message }) }
        # The files the marker lists (schema deskcheck.release/2), checked in the copy - the bytes that are
        # installed - before anything is replaced. A /1 marker lists none: not checked, as before. A /2 marker that
        # lists none is damaged, not old: refused.
        $listed = Get-ReleaseFileHashes $new
        if ($null -eq $listed) {
            $none = 'its marker deskcheck-release.json (deskcheck.release/2) lists no files'
            Exit-Refused 'setup.archive_mismatch' "$source does not match its marker: $none; nothing was changed" ([ordered]@{ what = 'folder'; expected = 'a marker that lists the release''s files'; actual = $none })
        }
        if ($listed.Count -gt 0) {
            $bad = @(foreach ($rel in $listed.Keys) {
                    $path = Join-Path $new ($rel.Replace('/', '\'))
                    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { "$rel (missing)" }
                    elseif ((Get-Sha256 $path) -ne $listed[$rel]) { "$rel (differs)" }
                })
            if ($bad.Count -gt 0) {
                $first = ($bad | Select-Object -First 5) -join ', '
                if ($bad.Count -gt 5) { $first += ", and $($bad.Count - 5) more" }
                Exit-Refused 'setup.archive_mismatch' "$source does not match its marker deskcheck-release.json: $first; nothing was changed" ([ordered]@{ what = 'folder'; expected = "the $($listed.Count) files its marker lists"; actual = $first })
            }
            $sha = "files checked ($($listed.Count))"
        }
    } elseif ($Archive) {
        Copy-Item -LiteralPath $Archive -Destination $zip
        if (Test-Path -LiteralPath "$Archive.sha256" -PathType Leaf) {
            $expected = Read-HashFile "$Archive.sha256"
            $sha = Get-Sha256 $zip
            if ($sha -ne $expected) {
                Exit-Refused 'setup.archive_mismatch' "$Archive does not match its .sha256" ([ordered]@{ what = 'sha256'; expected = $expected; actual = $sha })
            }
        }
    } else {
        Get-Remote $zipName $zip
        Get-Remote "$zipName.sha256" "$zip.sha256"
        $expected = Read-HashFile "$zip.sha256"
        $sha = Get-Sha256 $zip
        if ($sha -ne $expected) {
            Exit-Refused 'setup.archive_mismatch' "$source does not match its .sha256" ([ordered]@{ what = 'sha256'; expected = $expected; actual = $sha })
        }
    }
    if (-not $script:folder) {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        try { [IO.Compression.ZipFile]::ExtractToDirectory($zip, $new) }
        catch { Exit-Refused 'setup.archive_mismatch' "$source is not a readable zip: $($_.Exception.Message)" ([ordered]@{ what = 'zip'; expected = 'a zip'; actual = $_.Exception.Message }) }
    }
    # The installed copy carries no Mark of the Web: Explorer marks every file it unpacks from a downloaded
    # zip, Copy-Item keeps the mark, and Windows PowerShell's RemoteSigned then refuses the fleet module here and
    # every fleet script the golden build copies into its VM. The user's own folder keeps its marks. Unblock-File
    # leaves the mark on a read-only file without an error, so the copy's files are made writable first.
    Get-ChildItem -LiteralPath $new -Recurse -File -Force | ForEach-Object { $_.IsReadOnly = $false; $_ } | Unblock-File -ErrorAction Stop
    $marker = Get-ReleaseVersion $new
    if ($marker -ne $Version) {
        Exit-Refused 'setup.archive_mismatch' "$source holds release '$marker', not $Version" ([ordered]@{ what = 'version'; expected = $Version; actual = $marker })
    }
    # Checked before the swap: a runner-less archive never replaces the folder there.
    if (-not (Test-Path -LiteralPath (Join-Path $new 'runner\deskcheck.exe') -PathType Leaf)) {
        $what = if ($script:folder) { 'folder' } else { 'zip' }
        Exit-Refused 'setup.archive_mismatch' "$source has no runner\deskcheck.exe; nothing was changed" ([ordered]@{ what = $what; expected = 'runner\deskcheck.exe'; actual = 'missing' })
    }
    # The release records the archive it came from, and has the folder the fleet wrappers' leases go into: a
    # wrapper never makes it (a release moved aside by an install is never made again).
    if ($script:folder) {
        # No archive: a value no published hash equals, so the published archive replaces this copy.
        $markerSha = Get-Sha256 (Join-Path $new 'deskcheck-release.json')
        [IO.File]::WriteAllText((Join-Path $new 'installed-from.sha256'), "folder:$markerSha  deskcheck-release.json`n")
    } else {
        $zipSha = Get-Sha256 $zip
        [IO.File]::WriteAllText((Join-Path $new 'installed-from.sha256'), "$zipSha  $zipName`n")
    }
    New-Item -ItemType Directory -Force -Path (Join-Path $new 'inuse') | Out-Null
    # A parallel install of the same archive (another session) may have finished meanwhile: keep its folder, drop
    # this one. A folder install has no archive, so its commit alone is compared.
    if ($script:folder) { $wantCommit = Get-ReleaseCommit $new; $wantSha = '' } else { $wantSha = $zipSha }
    if (Test-Installed $root $Version $wantCommit $wantSha) { Write-State 'installed' ''; exit 0 }
    $movedAside = $false
    if (Test-Path -LiteralPath $root) {
        try { [IO.Directory]::Move($root, $old); $movedAside = $true }
        catch {
            # A file held open in it (an editor, a process started since the check): the folder stays as it was.
            $running = @(Get-UsersOf $root)
            if ($running.Count -eq 0) { $running = @("a file held open ($($_.Exception.Message))") }
            Exit-InUse $root $running
        }
    }
    try { [IO.Directory]::Move($new, $root) }
    catch {
        $why = $_.Exception.Message
        $state = 'the folder is as it was'
        $stranded = $null
        if ($movedAside) {
            # Put the old folder back; if even that fails, keep it where it is (never deleted) and say where:
            # details.old names it only then.
            try { [IO.Directory]::Move($old, $root) }
            catch { $state = "the old folder is at $old (move it back by hand)"; $stranded = $old; $old = '' }
        }
        Exit-Refused 'setup.release_swap_failed' "the new release could not be moved to $root ($why); $state" ([ordered]@{ root = $root; error = $why; old = $stranded })
    }
} finally {
    foreach ($d in $dl, $new, $old) {
        if ($d -and (Test-Path -LiteralPath $d)) { Remove-Item -LiteralPath $d -Recurse -Force -ErrorAction SilentlyContinue }
    }
}
if (-not (Test-Installed $root $Version)) {
    $what = if ($script:folder) { 'folder' } else { 'zip' }
    Exit-Refused 'setup.archive_mismatch' "$source unpacked, but $root has no runner\deskcheck.exe" ([ordered]@{ what = $what; expected = 'runner\deskcheck.exe'; actual = 'missing' })
}
Write-State 'installed' $sha
exit 0
