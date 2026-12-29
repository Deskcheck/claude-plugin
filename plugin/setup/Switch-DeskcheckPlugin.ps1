<#
.SYNOPSIS
  Moves Claude Code's deskcheck plugin to an installed release - releases\<version>, or with -Rollback the newest
  installed release below the plugin's version - after saying where it comes from now, and keeps the scopes it was
  installed at. Exit 0 shown or switched; 1 refused; 2 usage.

.DESCRIPTION
  The releases root is DESKCHECK_RELEASES when set (the tests' seam), else %LOCALAPPDATA%\Deskcheck\releases, where
  Install-DeskcheckRelease.ps1 installs each version beside the others. The target is <root>\<version>; with
  -Rollback, the folder of <root> with the greatest version below the plugin's own (.claude-plugin\plugin.json; the
  versions compare as numbers). A target counts only when it is a complete installed release: its marker
  deskcheck-release.json names its version, it holds runner\deskcheck.exe, the marketplace file
  .claude-plugin\marketplace.json, the plugin skills\claude\.claude-plugin\plugin.json and the archive's folders
  fleet\Deskcheck.Fleet, adapters and nuget, and it is no Deskcheck clone (what setup asks of a release,
  Test-MarketplaceRelease, so the plugin never moves onto a release setup would not take).

  Claude Code's files are in <config>\plugins, where <config> is CLAUDE_CONFIG_DIR when set (Claude Code reads the
  same variable), else %USERPROFILE%\.claude. The current folder is the installLocation of the marketplace
  "deskcheck" in known_marketplaces.json (else its directory source's path), or none. The plugin's installs are the
  deskcheck@deskcheck entries of installed_plugins.json: each has a scope - user, or project or local with the
  project folder (projectPath) it applies to. A current folder that is a Deskcheck clone (Deskcheck.sln and
  src\Deskcheck.Cli, or a git work tree with Directory.Build.props) is a developer's own tree and is never switched;
  that is checked first, before the target, so a clone with no installed release is still refused as a clone.
  The plugin is disabled at a scope when enabledPlugins "deskcheck@deskcheck" is false in that scope's settings
  file: <config>\settings.json (user), <project>\.claude\settings.json (project) and
  <project>\.claude\settings.local.json (local).
  The claude CLI is DESKCHECK_CLAUDE_EXE when set (the tests' seam), else the first claude on PATH.

  Claude Code copies the plugin into its plugin cache at install and loads it from there: each deskcheck@deskcheck
  entry's installPath (<config>\plugins\cache\deskcheck\deskcheck\<version>; measured on claude 2.1.337, a byte copy
  of the release's skills\claude). So a release folder rebuilt at the same version (Install-DeskcheckRelease replaces
  one whose commit differs) changes nothing until the plugin is installed again, and 'switched' is judged by content
  too: every install's installPath must hold the same files as <target>\skills\claude (SHA-256 of each of the
  release's files, by relative path; a file missing or different in the cache, or an installPath that is missing or
  cannot be read, is stale; a file only the cache has is ignored).

  -Mode Show (the default) prints one JSON object (schema deskcheck.plugin-switch/1) and runs nothing:
    {"schema", "status": "switched"|"switch"|"reinstall", "version": <target version>, "target": <folder>,
     "current": <folder>|null, "current_version": <its marker's version>|null, "plugin_version", "rollback": bool,
     "installs": [{"scope", "project": <folder>|null}], "fresh_install": bool,
     "skipped": [{"scope", "project", "reason"}], "disabled": [{"scope", "project": <folder>|null}],
     "stale": [{"scope", "project": <folder>|null, "install_path": <folder>|null}]}
  "installs": the installs Write makes at the target - one per deskcheck@deskcheck entry now, at its scope and in its
  project, or one at user scope when there is no entry at all; "fresh_install" is true then (the plugin is installed
  nowhere now). "skipped": an entry Write cannot make again (a project or local one whose project folder no longer
  exists, or is a UNC path while the claude found is a .cmd or .bat - cmd.exe, which runs an npm-installed claude,
  cannot work in a UNC folder - or a scope claude plugin install does not take); it is named here and not made.
  "disabled": where the plugin is disabled now (enabledPlugins false) in the settings file of a scope the plan installs
  at - user, or project or local in that install's project - which the install turns back on; Write disables it there
  again after the installs. A disable at a scope the plan makes no install at is left as it is.
  "stale": the installs at the target's version whose cache differs from the release.
  "switched": the marketplace's current folder is the target, installed_plugins.json has every one of "installs" at
  its scope and project with the target's version, the plugin is disabled at every one of "disabled", and no install
  is stale. "reinstall": all of that but some install is stale (the plugin Claude Code loads is an older copy).
  -Mode Write does nothing more when it is switched. Otherwise (switch or reinstall) it runs
    claude plugin marketplace remove deskcheck        (only when a deskcheck marketplace is there; Claude Code
                                                       uninstalls the plugin at every scope with it)
    claude plugin marketplace add "<target>"
    claude plugin install deskcheck@deskcheck --scope <scope>   (once per install; for project and local, run in
                                                                 that project's folder)
    claude plugin disable deskcheck@deskcheck --scope <scope>   (once per "disabled" entry; for project and local,
                                                                 in that project's folder)
  then reads the files again, and prints the same object, status switched, once the marketplace's folder is the
  target, every install is there with the target's version and a cache that matches the release, and the plugin is
  disabled where it was. The plugin that runs changes only when Claude Code is restarted.

  When add, an install, a disable, or the confirm fails, it puts the previous marketplace back (remove, add its folder
  or repository, with the branch or tag it was pinned to and its sparse paths, the same installs and disables; no
  install when the plugin was installed nowhere before) and refuses
  setup.plugin_switch_failed: details.step (remove, add, install, disable or confirm), details.exit_code,
  details.output (the last 20 lines), details.previous (the folder or repository put back, or null when there was
  none), details.restored (whether putting it back succeeded; when it did not, the message gives the commands to run
  by hand, one numbered command a line, starting with claude plugin marketplace remove deskcheck while a deskcheck
  marketplace is there; when it did, the message says "as before" only when Claude Code's files, read again, say so,
  else names what differs - the source or its branch or tag, its sparse paths, its automatic update, a settings file
  that declared the marketplace and no longer does (remove takes it out of every scope), an install that is missing or
  has another version - and names the skipped installs that were not made again, and on a
  reinstall run - the previous folder is the target - any install whose cache still differs from the release),
  details.leftover (with no previous marketplace: the deskcheck marketplace's folder the failed
  switch left, or null; the message gives the commands that finish the switch and the one that undoes it) and
  details.target (the release folder it switched to). A failed remove has changed nothing: nothing is put back,
  restored is true, and the message says nothing was changed.

  Refused, with nothing run: setup.marketplace_is_clone (details.current); setup.release_not_installed (the target
  is no complete installed release: details.target, details.missing, details.clone - the target is a Deskcheck
  clone); setup.no_earlier_release (-Rollback found none: details.releases, details.plugin_version);
  setup.claude_plugins_unreadable (known_marketplaces.json, installed_plugins.json or a settings file the disables are
  read from is there but empty or does not parse, so the marketplace, the installs or the disables to keep cannot be
  known: details.file); setup.marketplace_not_restorable (the deskcheck marketplace's source names no folder,
  repository or URL that claude plugin marketplace add takes, or names a marketplace file at a path of its own in the
  repository, which add takes no option for, so a failed switch could not put it back: details.current,
  details.source); setup.no_install_left (every deskcheck@deskcheck entry is skipped, so the switch
  would leave the plugin installed nowhere: details.skipped); setup.release_unreadable (a file of
  <target>\skills\claude cannot be read, so no cache can be compared with the release - it is no stale cache:
  details.target, details.file); setup.no_claude_cli (Write only: no claude on PATH and no DESKCHECK_CLAUDE_EXE
  program; the message lists the commands to run by hand, one numbered command a line, with
  claude plugin marketplace remove deskcheck only when a deskcheck marketplace is there). A usage error when neither LOCALAPPDATA nor DESKCHECK_RELEASES is set.

  Exit codes: 0 Show printed, or Write switched; 1 a refusal (the envelope {"code", "message", "details"} on stderr);
  2 a usage error.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Switch-DeskcheckPlugin.ps1 -Version 0.1.2 -Mode Write
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Switch-DeskcheckPlugin.ps1 -Rollback -Mode Show
#>
param(
    # The release to switch to, x.y.z.
    [string]$Version = '',
    # Switch to the newest installed release below the plugin's version instead.
    [switch]$Rollback,
    # Show or Write.
    [string]$Mode = 'Show'
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

$MarketplaceName = 'deskcheck'
$PluginKey = "$MarketplaceName@$MarketplaceName"

# A version x.y.z as a [version] that compares as numbers, or $null.
function ConvertTo-ReleaseVersion([string]$Text) {
    if ($Text -notmatch '^\d+\.\d+\.\d+\z') { return $null }
    try { [version]$Text } catch { $null }
}

# Get-ReleaseGaps' entry for a folder that is a Deskcheck clone (no part it lacks).
$CloneGap = 'is a Deskcheck clone'

# What a complete installed release of $V lacks in $Dir, and $CloneGap when it is a clone: an empty list when neither.
function Get-ReleaseGaps([string]$Dir, [string]$V) {
    if (-not (Test-Path -LiteralPath $Dir -PathType Container)) { return @('the folder') }
    $gaps = @()
    $marker = Get-ReleaseVersion $Dir
    if ($marker -ne $V) { $gaps += "deskcheck-release.json naming $V" }
    if (-not (Test-ReleaseRunner $Dir)) { $gaps += 'runner\deskcheck.exe' }
    foreach ($file in '.claude-plugin\marketplace.json', 'skills\claude\.claude-plugin\plugin.json') {
        if (-not (Test-Path -LiteralPath (Join-Path $Dir $file) -PathType Leaf)) { $gaps += $file }
    }
    foreach ($sub in Get-ReleaseLayoutFolders) {
        if (-not (Test-Path -LiteralPath (Join-Path $Dir $sub) -PathType Container)) { $gaps += "$sub\" }
    }
    if (Test-DeskcheckClone $Dir) { $gaps += $CloneGap }
    $gaps
}

# Claude Code's folder: CLAUDE_CONFIG_DIR (Claude Code's own variable), else %USERPROFILE%\.claude.
function Get-ClaudeConfigDir {
    if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $env:USERPROFILE '.claude' }
}

function Get-KnownMarketplacesPath { Join-Path (Get-ClaudeConfigDir) 'plugins\known_marketplaces.json' }
function Get-InstalledPluginsPath { Join-Path (Get-ClaudeConfigDir) 'plugins\installed_plugins.json' }

# A JSON file as {exists, doc, ok}: ok is false only when the file is there but empty or does not parse.
function Read-JsonFile([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return [pscustomobject]@{ exists = $false; doc = $null; ok = $true } }
    $doc = $null
    try { $doc = [IO.File]::ReadAllText($Path) | ConvertFrom-Json } catch { $doc = $null }
    [pscustomobject]@{ exists = $true; doc = $doc; ok = $null -ne $doc }
}

# The deskcheck marketplace as known_marketplaces.json has it: {location, argument, kind, path, sparse, auto} - its folder
# (installLocation, else a directory source's path; $null when neither), what `claude plugin marketplace add` takes to
# make it again (a folder, a repository with #<branch or tag>, or a URL; $null when none), its source's kind, the
# marketplace file's place in the repository when it is not the usual one (else ''), the sparse paths of its checkout and
# whether it updates by itself - or $null when there is none (no file, no entry, or a file that does not parse).
function Get-CurrentMarketplace {
    $doc = (Read-JsonFile (Get-KnownMarketplacesPath)).doc
    if (-not $doc -or -not $doc.PSObject.Properties[$MarketplaceName]) { return $null }
    $entry = $doc.$MarketplaceName
    $location = $null
    $argument = $null
    $path = ''
    $sparse = @()
    $kind = ''
    if ($entry.PSObject.Properties['source'] -and $entry.source) {
        $src = $entry.source
        $kind = if ($src.PSObject.Properties['source']) { [string]$src.source } else { '' }
        # A github or git source may hold a path too: marketplace.json's place inside the repository, no folder here.
        $order = if ($kind -in 'github', 'git') { 'repo', 'url' } else { 'path', 'repo', 'url' }
        foreach ($name in $order) {
            if ($src.PSObject.Properties[$name] -and [string]$src.$name) { $argument = [string]$src.$name; break }
        }
        if ($argument -and $kind -in 'github', 'git') {
            # The branch or tag it was pinned to: claude plugin marketplace add takes it as <repository>#<ref>.
            if ($src.PSObject.Properties['ref'] -and [string]$src.ref) { $argument += '#' + [string]$src.ref }
            if ($src.PSObject.Properties['path'] -and [string]$src.path) { $path = [string]$src.path }
            if (($path.Replace('\', '/') -replace '^\./', '') -eq '.claude-plugin/marketplace.json') { $path = '' }
            if ($src.PSObject.Properties['sparsePaths']) { $sparse = @($src.sparsePaths | Where-Object { $_ } | ForEach-Object { [string]$_ }) }
        }
        if ($kind -eq 'directory' -and $argument) { $location = $argument }
    }
    if ($entry.PSObject.Properties['installLocation'] -and [string]$entry.installLocation) { $location = [string]$entry.installLocation }
    $auto = [bool]($entry.PSObject.Properties['autoUpdate'] -and $entry.autoUpdate)
    [pscustomobject]@{ location = $location; argument = $argument; kind = $kind; path = $path; sparse = $sparse; auto = $auto }
}

# The deskcheck@deskcheck entries of installed_plugins.json, each {scope, project (projectPath or $null), version,
# install_path (installPath or $null)};
# none when there is no file or no entry (an unreadable file is refused before this is asked, then counts as none).
function Get-PluginInstalls {
    $doc = (Read-JsonFile (Get-InstalledPluginsPath)).doc
    if (-not $doc -or -not $doc.PSObject.Properties['plugins'] -or -not $doc.plugins) { return }
    $entries = $doc.plugins.PSObject.Properties[$PluginKey]
    if (-not $entries) { return }
    foreach ($e in @($entries.Value)) {
        if (-not $e) { continue }
        [pscustomobject]@{
            scope   = if ($e.PSObject.Properties['scope']) { [string]$e.scope } else { '' }
            project = if ($e.PSObject.Properties['projectPath'] -and [string]$e.projectPath) { [string]$e.projectPath } else { $null }
            version = if ($e.PSObject.Properties['version']) { [string]$e.version } else { '' }
            install_path = if ($e.PSObject.Properties['installPath'] -and [string]$e.installPath) { [string]$e.installPath } else { $null }
        }
    }
}

# A folder's full path without a trailing backslash (a drive root keeps its own), for comparing two folders.
function Get-FolderKey([string]$Path) {
    if (-not $Path) { return '' }
    try { $full = [IO.Path]::GetFullPath($Path) } catch { return $Path }
    if ($full.Length -gt 3) { $full = $full.TrimEnd('\') }
    $full.ToLowerInvariant()
}

# The installs Write makes at the target: {installs: [{scope, project}], skipped: [{scope, project, reason}], fresh} -
# every deskcheck@deskcheck entry now, once per scope and project; one at user scope when there is none at all (fresh).
# A UNC project folder is skipped when the claude found is a .cmd or .bat: cmd.exe, which runs it, cannot work in one
# (it falls back to its Windows folder), so the install would land in the wrong project; a claude.exe works there.
function Get-InstallPlan([bool]$ClaudeIsCmd) {
    $make = @()
    $skip = @()
    $seen = @{}
    foreach ($e in @(Get-PluginInstalls)) {
        $key = $e.scope + '|' + (Get-FolderKey $e.project)
        if ($seen.ContainsKey($key)) { continue }
        $seen[$key] = $true
        if (@('user', 'project', 'local') -notcontains $e.scope) {
            $skip += [ordered]@{ scope = $e.scope; project = $e.project; reason = "claude plugin install takes no scope $($e.scope)" }
            continue
        }
        if ($e.scope -eq 'user') { $make += [ordered]@{ scope = 'user'; project = $null }; continue }
        if ($ClaudeIsCmd -and $e.project -and $e.project.StartsWith('\\')) {
            $skip += [ordered]@{ scope = $e.scope; project = $e.project; reason = 'a UNC project folder, where cmd.exe (which runs this claude) cannot run claude plugin install; install it there by hand' }
            continue
        }
        if (-not (Test-ProjectFolder $e.project)) {
            $skip += [ordered]@{ scope = $e.scope; project = $e.project; reason = 'the project folder no longer exists' }
            continue
        }
        $make += [ordered]@{ scope = $e.scope; project = $e.project }
    }
    $fresh = $make.Count -eq 0 -and $skip.Count -eq 0
    if ($fresh) { $make += [ordered]@{ scope = 'user'; project = $null } }
    [pscustomobject]@{ installs = $make; skipped = $skip; fresh = $fresh }
}

# Whether a project folder is there; one that cannot be reached (a UNC share that is gone) is not.
function Test-ProjectFolder([string]$Path) {
    if (-not $Path) { return $false }
    try { Test-Path -LiteralPath $Path -PathType Container } catch { $false }
}

# An install as words: "user scope", or "local scope in <project>".
function Format-Install($Install) {
    if ($Install.project) { "$($Install.scope) scope in $($Install.project)" } else { "$($Install.scope) scope" }
}

# The settings file of a scope: <config>\settings.json (user), <project>\.claude\settings.json (project),
# <project>\.claude\settings.local.json (local).
function Get-SettingsFile([string]$Scope, [string]$Project) {
    if ($Scope -eq 'user') { return Join-Path (Get-ClaudeConfigDir) 'settings.json' }
    $name = if ($Scope -eq 'project') { 'settings.json' } else { 'settings.local.json' }
    Join-Path (Join-Path $Project '.claude') $name
}

# Whether enabledPlugins "deskcheck@deskcheck" is false in the scope's settings file (a file that is missing or does not
# parse disables nothing; Get-DisabledScopes refuses one that does not parse before anything is run).
function Test-PluginDisabled([string]$Scope, [string]$Project) {
    $doc = (Read-JsonFile (Get-SettingsFile $Scope $Project)).doc
    if (-not $doc -or -not $doc.PSObject.Properties['enabledPlugins'] -or -not $doc.enabledPlugins) { return $false }
    $p = $doc.enabledPlugins.PSObject.Properties[$PluginKey]
    [bool]($p -and $p.Value -is [bool] -and -not $p.Value)
}

# Where the plugin is disabled now, as [{scope, project}]: in the settings file of the scope of each install of the plan
# (user, or project or local in its project), the one that install turns back on. A disable at a scope the plan makes
# no install at stays as it is, and disabling there could fail (no install at that scope). A settings file that is there
# but empty or does not parse is refused: whether the plugin is disabled there cannot be known.
function Get-DisabledScopes($Plan) {
    $list = @()
    foreach ($i in $Plan.installs) {
        $file = Get-SettingsFile $i.scope $i.project
        if (-not (Read-JsonFile $file).ok) {
            Exit-Refused 'setup.claude_plugins_unreadable' "$file is empty or does not parse, so whether the plugin is disabled there cannot be read; nothing was run: mend the file, or switch by hand" ([ordered]@{ file = $file })
        }
        if (Test-PluginDisabled $i.scope $i.project) { $list += [ordered]@{ scope = $i.scope; project = $i.project } }
    }
    $list
}

# The entries of "disabled" where the plugin is not disabled now, as words.
function Get-MissingDisables($Disabled) {
    foreach ($d in @($Disabled)) { if (-not (Test-PluginDisabled $d.scope $d.project)) { Format-Install $d } }
}

# The installs of the plan that installed_plugins.json does not have at their scope and project with $V, as words.
function Get-MissingInstalls($Plan, [string]$V) {
    $now = @(Get-PluginInstalls)
    foreach ($i in $Plan.installs) {
        $key = Get-FolderKey $i.project
        $hit = @($now | Where-Object { $_.scope -eq $i.scope -and (Get-FolderKey $_.project) -eq $key -and $_.version -eq $V })
        if ($hit.Count -eq 0) { Format-Install $i }
    }
}

# SHA-256 of a file, as hex.
function Get-FileSha256([string]$Path) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $stream = [IO.File]::OpenRead($Path)
        try { [BitConverter]::ToString($sha.ComputeHash($stream)) } finally { $stream.Dispose() }
    }
    finally { $sha.Dispose() }
}

# Every file of the target's plugin (<target>\skills\claude) as {rel, length, hash}, read once, before any cache is
# compared with it: a release file that cannot be read is refused setup.release_unreadable (it is no stale cache).
function Get-ReleasePluginFiles {
    if ($null -eq $script:ReleaseFiles) {
        $root = Join-Path $target 'skills\claude'
        $file = $root
        try {
            $root = (Get-Item -LiteralPath $root).FullName.TrimEnd('\')
            $files = @(Get-ChildItem -LiteralPath $root -Recurse -File -Force -ErrorAction Stop)
            $script:ReleaseFiles = @(foreach ($f in $files) {
                    $file = $f.FullName
                    [pscustomobject]@{ rel = $f.FullName.Substring($root.Length + 1); length = $f.Length; hash = Get-FileSha256 $f.FullName } })
        }
        catch {
            Exit-Refused 'setup.release_unreadable' "$file of the release $target cannot be read ($($_.Exception.Message)), so the plugin cache cannot be compared with the release; nothing was run: close what holds it, or mend the release with Install-DeskcheckRelease.ps1" ([ordered]@{ target = $target; file = $file })
        }
    }
    $script:ReleaseFiles
}

# Whether a plugin cache folder holds every file of the target's plugin, byte for byte (a file only the cache has is
# ignored); a folder that is missing or cannot be read does not.
function Test-CacheMatches([string]$Path) {
    if (-not $Path) { return $false }
    $release = @(Get-ReleasePluginFiles)
    try {
        if (-not (Test-Path -LiteralPath $Path -PathType Container)) { return $false }
        foreach ($f in $release) {
            $copy = Join-Path $Path $f.rel
            if (-not [IO.File]::Exists($copy)) { return $false }
            if ((New-Object IO.FileInfo $copy).Length -ne $f.length) { return $false }
            if ((Get-FileSha256 $copy) -ne $f.hash) { return $false }
        }
    }
    catch { return $false }
    $true
}

# The installs of the plan that installed_plugins.json has at $V but whose cache (installPath) differs from the target's
# plugin, as [{scope, project, install_path}].
function Get-StaleInstalls($Plan, [string]$V) {
    $now = @(Get-PluginInstalls)
    $verdict = @{}
    foreach ($i in $Plan.installs) {
        $key = Get-FolderKey $i.project
        $hit = @($now | Where-Object { $_.scope -eq $i.scope -and (Get-FolderKey $_.project) -eq $key -and $_.version -eq $V })
        if ($hit.Count -eq 0) { continue }
        $path = $hit[0].install_path
        $pathKey = if ($path) { Get-FolderKey $path } else { '' }
        if (-not $verdict.ContainsKey($pathKey)) { $verdict[$pathKey] = Test-CacheMatches $path }
        if (-not $verdict[$pathKey]) { [ordered]@{ scope = $i.scope; project = $i.project; install_path = $path } }
    }
}

# A Deskcheck clone, or a work tree of one (a worktree's .git is a file): never switched.
function Test-CloneFolder([string]$Dir) {
    if (-not $Dir -or -not (Test-Path -LiteralPath $Dir -PathType Container)) { return $false }
    if (Test-DeskcheckClone $Dir) { return $true }
    (Test-Path -LiteralPath (Join-Path $Dir '.git')) -and (Test-Path -LiteralPath (Join-Path $Dir 'Directory.Build.props') -PathType Leaf)
}

function Find-ClaudeCli {
    if ($env:DESKCHECK_CLAUDE_EXE) {
        if (Test-Path -LiteralPath $env:DESKCHECK_CLAUDE_EXE -PathType Leaf) { return $env:DESKCHECK_CLAUDE_EXE }
        return $null
    }
    @(Find-ProgramOnPath 'claude')[0]
}

function Get-State {
    $current = Get-CurrentMarketplace
    $location = if ($current) { $current.location } else { $null }
    $currentVersion = if ($location -and (Test-Path -LiteralPath $location -PathType Container)) { Get-ReleaseVersion $location } else { $null }
    $stale = @(Get-StaleInstalls $plan $Version)
    $at = [bool]$location -and (Get-FolderKey $location) -eq (Get-FolderKey $target) -and
        @(Get-MissingInstalls $plan $Version).Count -eq 0 -and @(Get-MissingDisables $disabled).Count -eq 0
    $status = 'switch'
    if ($at) { $status = if ($stale.Count -gt 0) { 'reinstall' } else { 'switched' } }
    [ordered]@{
        schema          = 'deskcheck.plugin-switch/1'
        status          = $status
        version         = $Version
        target          = $target
        current         = $location
        current_version = $currentVersion
        plugin_version  = $plugin
        rollback        = [bool]$Rollback
        installs        = @($plan.installs)
        fresh_install   = [bool]$plan.fresh
        skipped         = @($plan.skipped)
        disabled        = @($disabled)
        stale           = $stale
    }
}

function Write-State($State) {
    [Console]::Out.Write((ConvertTo-AsciiJson (ConvertTo-Json -Depth 5 -InputObject $State)) + "`n")
}

# claude writes UTF-8 whatever the console's code page is. What cmd.exe itself says for an npm claude.cmd (node is not on
# PATH, say) is in the console's code page: its letters outside ASCII are lost here; the exit code is not affected.
function Invoke-Claude([string[]]$Arguments, [string]$WorkingDirectory = '') {
    try { Invoke-Program $claude $Arguments @{} $WorkingDirectory -Encoding ([Text.Encoding]::UTF8) }
    catch { [pscustomobject]@{ Code = $null; Lines = @($_.Exception.Message) } }
}

# claude plugin install for each install of the plan, in its project's folder for project and local: $null when every
# one succeeded, else {Result, Install} of the first that failed.
function Invoke-Installs($Plan) {
    foreach ($i in $Plan.installs) {
        $dir = if ($i.project) { $i.project } else { '' }
        $r = Invoke-Claude @('plugin', 'install', $PluginKey, '--scope', $i.scope) $dir
        if ($r.Code -ne 0) { return [pscustomobject]@{ Result = $r; Install = $i } }
    }
    $null
}

# claude plugin disable for each entry of "disabled" the installs turned back on, in its project's folder for project
# and local: $null when every one succeeded, else {Result, Install} of the first that failed. An entry still disabled
# is left alone (claude refuses to disable a plugin that is disabled already).
function Invoke-Disables($Disabled) {
    foreach ($d in @($Disabled)) {
        if (Test-PluginDisabled $d.scope $d.project) { continue }
        $dir = if ($d.project) { $d.project } else { '' }
        $r = Invoke-Claude @('plugin', 'disable', $PluginKey, '--scope', $d.scope) $dir
        if ($r.Code -ne 0) { return [pscustomobject]@{ Result = $r; Install = $d } }
    }
    $null
}

# The install and disable commands of a plan, each "claude ..." with the folder to run it in. Every disable is one the
# installs turn back on (Get-DisabledScopes), so none meets a plugin that is disabled already.
function Get-InstallCommands($Plan, $Disabled) {
    foreach ($i in $Plan.installs) {
        $line = "claude plugin install $PluginKey --scope $($i.scope)"
        if ($i.project) { $line += " (run in `"$($i.project)`")" }
        $line
    }
    foreach ($d in @($Disabled)) {
        $line = "claude plugin disable $PluginKey --scope $($d.scope)"
        if ($d.project) { $line += " (run in `"$($d.project)`")" }
        $line
    }
}

# Commands as a numbered list, one a line.
function Format-CommandList([string[]]$Commands) {
    $n = 0
    (@($Commands) | ForEach-Object { $n++; "$n. $_" }) -join "`n"
}

# The settings files of the plan's scopes that declare the deskcheck marketplace (extraKnownMarketplaces).
function Get-DeclaringFiles($Plan) {
    $files = @(Get-SettingsFile 'user' '') + @($Plan.installs | Where-Object { $_.project } | ForEach-Object { Get-SettingsFile $_.scope $_.project })
    foreach ($file in @($files | Select-Object -Unique)) {
        $doc = (Read-JsonFile $file).doc
        if (-not $doc -or -not $doc.PSObject.Properties['extraKnownMarketplaces'] -or -not $doc.extraKnownMarketplaces) { continue }
        if ($doc.extraKnownMarketplaces.PSObject.Properties[$MarketplaceName]) { $file }
    }
}

# What is not as it was once the previous marketplace is back, read from Claude Code's files again (add says 0 also when
# it leaves a part out): the marketplace's source, sparse paths, automatic update and declarations, and an install that is
# missing or has another version (a repository's branch moved on since). Nothing: as before.
function Get-RestoreDifferences {
    $there = Get-CurrentMarketplace
    if (-not $there) { 'known_marketplaces.json does not name it' }
    else {
        if ($there.argument -ne $before.argument -and (Get-FolderKey $there.argument) -ne (Get-FolderKey $before.argument)) {
            "its source is $($there.argument), it was $($before.argument)"
        }
        if (($there.sparse -join '|') -ne ($before.sparse -join '|')) { "its sparse paths are '$($there.sparse -join ' ')', they were '$($before.sparse -join ' ')'" }
        if ($there.auto -ne $before.auto) { "its automatic update is $(if ($there.auto) { 'on' } else { 'off' }), it was $(if ($before.auto) { 'on' } else { 'off' })" }
    }
    $declaring = @(Get-DeclaringFiles $plan)
    foreach ($file in $declaredBefore) { if ($declaring -notcontains $file) { "$file does not declare the marketplace any more" } }
    if ($plan.fresh) { return }
    $now = @(Get-PluginInstalls)
    foreach ($i in $plan.installs) {
        $key = Get-FolderKey $i.project
        $same = { $_.scope -eq $i.scope -and (Get-FolderKey $_.project) -eq $key }
        $was = @($installsBefore | Where-Object $same)[0]
        $is = @($now | Where-Object $same)[0]
        if (-not $is) { "the plugin is not installed at $(Format-Install $i), run: $(Get-InstallCommands ([pscustomobject]@{ installs = @($i) }) @())" }
        elseif ($was -and $was.version -ne $is.version) { "the plugin at $(Format-Install $i) is version $($is.version), it was $($was.version)" }
    }
}

# Puts the previous marketplace back and refuses setup.plugin_switch_failed for the step that failed. A failed remove
# has changed nothing, so nothing is put back.
function Exit-SwitchFailed([string]$Step, $Result, [string]$Message) {
    $restored = $false
    $leftover = $null
    $previous = if ($before) { $before.argument } else { $null }
    if ($Step -eq 'remove') {
        $restored = $true
        $said = 'nothing was changed: the deskcheck marketplace and the plugin are as they were'
    }
    elseif ($previous) {
        # What was there before: the plan's installs and disables, or none when the plugin was installed nowhere.
        $back = if ($plan.fresh) { [pscustomobject]@{ installs = @() } } else { $plan }
        $backDisabled = @()
        if (-not $plan.fresh) { $backDisabled = @($disabled) }
        if (Get-CurrentMarketplace) { $null = Invoke-Claude @('plugin', 'marketplace', 'remove', $MarketplaceName) }
        $sparse = @($before.sparse)
        $addArguments = @('plugin', 'marketplace', 'add', $previous)
        if ($sparse.Count -gt 0) { $addArguments += @('--sparse') + $sparse }
        $add = Invoke-Claude $addArguments
        if ($add.Code -eq 0 -and $null -eq (Invoke-Installs $back)) { $restored = $null -eq (Invoke-Disables $backDisabled) }
        # @() around the whole if: its value goes down the pipeline, where an empty list becomes $null, which has no Count.
        $unlike = @(if ($restored) { Get-RestoreDifferences })
        $said = if ($restored -and $plan.fresh) {
                    if ($unlike.Count -gt 0) { "the previous marketplace $previous is back, with the plugin installed nowhere, but not as before: $($unlike -join '; ')" }
                    else { "the previous marketplace $previous is back, with the plugin installed nowhere, as before" }
                }
                elseif ($restored) {
                    $words = if ($unlike.Count -gt 0) { "the previous marketplace $previous is back, but not as before: $($unlike -join '; ')" }
                             elseif (@($plan.skipped).Count -gt 0) { "the previous marketplace $previous is back, but not with every install" }
                             else { "the previous marketplace $previous is back, installed as before" }
                    # A reinstall run puts back the target itself: its installs may still hold the old cached copy.
                    $stale = @()
                    if ((Get-FolderKey $previous) -eq (Get-FolderKey $target)) { $stale = @(Get-StaleInstalls $plan $Version) }
                    if ($stale.Count -gt 0) {
                        $words += "; the plugin cache still differs from the release at $(@($stale | ForEach-Object { "$(Format-Install $_) ($($_.install_path))" }) -join '; ')"
                    }
                    if (@($plan.skipped).Count -gt 0) {
                        $words += "; not made again (skipped): $(@($plan.skipped | ForEach-Object { "$(Format-Install $_) ($($_.reason))" }) -join '; ')"
                    }
                    $words
                }
                else {
                    $commands = @()
                    if (Get-CurrentMarketplace) { $commands += "claude plugin marketplace remove $MarketplaceName" }
                    $commands += "claude plugin marketplace add `"$previous`"" + $(if ($sparse.Count -gt 0) { ' --sparse ' + (@($sparse | ForEach-Object { "`"$_`"" }) -join ' ') })
                    $commands += @(Get-InstallCommands $back $backDisabled)
                    "the previous marketplace $previous could not be put back; run these by hand:`n$(Format-CommandList $commands)"
                }
    }
    else {
        $now = Get-CurrentMarketplace
        if ($now) { $leftover = if ($now.location) { $now.location } else { $now.argument } }
        $said = if ($leftover) {
                    "there was no previous deskcheck marketplace; the switch left the deskcheck marketplace $leftover. " +
                    "To finish the switch, run:`n$(Format-CommandList @(Get-InstallCommands $plan $disabled))`n" +
                    "To undo it instead, run:`n$(Format-CommandList @("claude plugin marketplace remove $MarketplaceName"))"
                }
                else { 'there was no previous deskcheck marketplace, and none is there now: nothing is left to undo' }
    }
    $lines = if ($Result) { @($Result.Lines | Select-Object -Last 20) } else { @() }
    $code = if ($Result) { $Result.Code } else { $null }
    Exit-Refused 'setup.plugin_switch_failed' "$Message; $said" ([ordered]@{
            step = $Step; exit_code = $code; output = $lines; previous = $previous; restored = $restored; leftover = $leftover
            target = $target })
}

# --- usage --------------------------------------------------------------------------------------------------
if ($args.Count -gt 0) { Exit-Usage "unknown parameter or argument: $($args -join ' ')" }
$modes = @('Show', 'Write')
$Mode = @($modes | Where-Object { $_ -eq $Mode })[0]
if (-not $Mode) { Exit-Usage "unknown mode; the modes are $($modes -join ', ')" }
if ($Version -and $Rollback) { Exit-Usage 'give -Version <x.y.z> or -Rollback, not both' }
if (-not $Version -and -not $Rollback) { Exit-Usage 'give -Version <x.y.z> (the release to switch to) or -Rollback' }
if ($Version -and -not (ConvertTo-ReleaseVersion $Version)) { Exit-Usage "-Version is not x.y.z: $Version" }
$releases = Get-ReleasesRoot
if (-not $releases) { Exit-Usage 'neither LOCALAPPDATA nor DESKCHECK_RELEASES is set: no releases folder' }
$plugin = Get-PluginVersion
$script:ReleaseFiles = $null

# --- Claude Code's files, and a clone first -------------------------------------------------------------------
foreach ($file in (Get-KnownMarketplacesPath), (Get-InstalledPluginsPath)) {
    if (-not (Read-JsonFile $file).ok) {
        Exit-Refused 'setup.claude_plugins_unreadable' "$file is empty or does not parse, so the deskcheck marketplace and the installs to keep cannot be read; nothing was run: mend the file, or switch by hand" ([ordered]@{ file = $file })
    }
}
$before = Get-CurrentMarketplace
$installsBefore = @(Get-PluginInstalls)
if ($before -and (Test-CloneFolder $before.location)) {
    Exit-Refused 'setup.marketplace_is_clone' "the deskcheck marketplace is the Deskcheck clone $($before.location): a developer's own tree is never switched; switch it by hand if you mean to" ([ordered]@{ current = $before.location })
}

# --- the target ---------------------------------------------------------------------------------------------
if ($Rollback) {
    $below = ConvertTo-ReleaseVersion $plugin
    $best = $null
    if ($below -and (Test-Path -LiteralPath $releases -PathType Container)) {
        foreach ($dir in @(Get-ChildItem -LiteralPath $releases -Directory -ErrorAction SilentlyContinue)) {
            $v = ConvertTo-ReleaseVersion $dir.Name
            if (-not $v -or $v -ge $below) { continue }
            if (@(Get-ReleaseGaps $dir.FullName $dir.Name).Count -gt 0) { continue }
            if (-not $best -or $v -gt $best.v) { $best = [pscustomobject]@{ v = $v; name = $dir.Name } }
        }
    }
    if (-not $best) {
        $what = if ($below) { "no complete release below the plugin's version $plugin is installed under $releases" }
                elseif ($plugin) { "the plugin's .claude-plugin\plugin.json names no version x.y.z (it names '$plugin'), so no release below it can be picked" }
                else { "the plugin's .claude-plugin\plugin.json names no version x.y.z (it names none), so no release below it can be picked" }
        Exit-Refused 'setup.no_earlier_release' "$what; install the one to go back to with Install-DeskcheckRelease.ps1 -Mode Write -Archive <zip> -Version <version>, then switch with -Version <version>" ([ordered]@{ releases = $releases; plugin_version = $plugin })
    }
    $Version = $best.name
}
$target = Join-Path $releases $Version
if (Test-Path -LiteralPath $target -PathType Container) { $target = (Resolve-Path -LiteralPath $target).ProviderPath }
$gaps = @(Get-ReleaseGaps $target $Version)
if ($gaps.Count -gt 0) {
    $clone = $gaps -contains $CloneGap
    $missing = @($gaps | Where-Object { $_ -ne $CloneGap })
    $why = @()
    if ($missing.Count -gt 0) { $why += "missing: $($missing -join ', ')" }
    if ($clone) { $why += "it $CloneGap, a developer's own tree" }
    Exit-Refused 'setup.release_not_installed' "$target is no complete installed release $Version ($($why -join '; ')); install it with Install-DeskcheckRelease.ps1 -Mode Write -Archive <zip> -Version $Version" ([ordered]@{ target = $target; missing = $missing; clone = $clone })
}

if ($before -and -not $before.argument) {
    Exit-Refused 'setup.marketplace_not_restorable' "the deskcheck marketplace (source $($before.kind), at $($before.location)) names no folder, repository or URL that claude plugin marketplace add takes, so a failed switch could not put it back; switch it by hand" ([ordered]@{ current = $before.location; source = $before.kind })
}
if ($before -and $before.path) {
    Exit-Refused 'setup.marketplace_not_restorable' "the deskcheck marketplace $($before.argument) keeps its marketplace file at $($before.path), and claude plugin marketplace add has no option for that, so a failed switch could not put it back; nothing was run: switch it by hand" ([ordered]@{ current = $before.location; source = $before.kind })
}
$claude = Find-ClaudeCli
$plan = Get-InstallPlan ([bool]$claude -and $claude -match '\.(cmd|bat)$')
if (@($plan.installs).Count -eq 0) {
    $where = @($plan.skipped | ForEach-Object { "$(Format-Install $_) ($($_.reason))" }) -join '; '
    Exit-Refused 'setup.no_install_left' "every install of $PluginKey would be skipped ($where), so the switch would leave the plugin installed nowhere; nothing was run: install it by hand where you use it" ([ordered]@{ skipped = @($plan.skipped) })
}
$disabled = @(Get-DisabledScopes $plan)
$declaredBefore = @(Get-DeclaringFiles $plan)
$null = Get-ReleasePluginFiles

$state = Get-State
if ($Mode -eq 'Show' -or $state.status -eq 'switched') {
    Write-State $state
    exit 0
}

# --- Write --------------------------------------------------------------------------------------------------
if (-not $claude) {
    $commands = @()
    if ($before) { $commands += "claude plugin marketplace remove $MarketplaceName" }
    $commands += "claude plugin marketplace add `"$target`""
    $commands += @(Get-InstallCommands $plan $disabled)
    Exit-Refused 'setup.no_claude_cli' "no claude command on PATH: run these from a terminal where claude runs:`n$(Format-CommandList $commands)" ([ordered]@{ target = $target })
}
if ($before) {
    $r = Invoke-Claude @('plugin', 'marketplace', 'remove', $MarketplaceName)
    if ($r.Code -ne 0) { Exit-SwitchFailed 'remove' $r "claude plugin marketplace remove $MarketplaceName failed with exit code $($r.Code)" }
}
$r = Invoke-Claude @('plugin', 'marketplace', 'add', $target)
if ($r.Code -ne 0) { Exit-SwitchFailed 'add' $r "claude plugin marketplace add `"$target`" failed with exit code $($r.Code)" }
$failed = Invoke-Installs $plan
if ($failed) { Exit-SwitchFailed 'install' $failed.Result "claude plugin install $PluginKey at $(Format-Install $failed.Install) failed with exit code $($failed.Result.Code)" }
$failed = Invoke-Disables $disabled
if ($failed) { Exit-SwitchFailed 'disable' $failed.Result "claude plugin disable $PluginKey --scope $($failed.Install.scope) ($(Format-Install $failed.Install)) failed with exit code $($failed.Result.Code)" }
$state = Get-State
if ($state.status -ne 'switched') {
    $missing = @(Get-MissingInstalls $plan $Version)
    $undisabled = @(Get-MissingDisables $disabled)
    $what = if ((Get-FolderKey $state.current) -ne (Get-FolderKey $target)) { "known_marketplaces.json does not name $target for the deskcheck marketplace after the switch (it names $($state.current))" }
            elseif ($missing.Count -gt 0) { "installed_plugins.json has no $PluginKey $Version at $($missing -join '; ') after the switch" }
            elseif ($undisabled.Count -gt 0) { "the plugin is not disabled again at $($undisabled -join '; ') after the switch" }
            else { "the plugin cache does not hold the release's files after the switch at $(@($state.stale | ForEach-Object { "$(Format-Install $_) ($($_.install_path))" }) -join '; ')" }
    Exit-SwitchFailed 'confirm' $null $what
}
Write-State $state
exit 0
