<#
.SYNOPSIS
  Writes the project's way into the fleet: .deskcheck\deskcheck-fleet.ps1, and a Fleet section in
  gui-tests\AGENT-NOTES.md that names it. Exit 0 shown, written or renewed; 1 refused, or not renewed; 2 usage.

.DESCRIPTION
  The wrapper .deskcheck\deskcheck-fleet.ps1 (UTF-8 with a byte-order mark; git-ignored by deskcheck init, so it
  may hold this machine's paths)
  calls the Deskcheck source's (the installed release's, or a clone's) fleet\Deskcheck.Fleet\deskcheck-fleet.ps1 with every argument it was given, plus -ProjectRoot
  <project> and -RunnerBin <project>\.deskcheck\fleet-bin, and returns its exit code. With -SourceDir it also hands
  the gate where the application's sources are (-SourceFilter: which files there are sources; -BuildFile: which
  files the application's build writes, the exe alone without it): the gate then
  refuses (71) a run whose application build is older than the newest source, so a build from before the last edit is
  never run as today's (the gate's -AllowStaleExe runs it on purpose). The gate pushes a runner bin
  tree laid out as a build leaves it (<bin>\Release\net9.0-windows\deskcheck.exe); the setup publishes the runner
  flat into .deskcheck\bin, so the wrapper keeps a copy in that layout under .deskcheck\fleet-bin, made again
  whenever the runner's build stamp (deskcheck.build.json) changes. From a release, it holds a lease while the gate
  runs (<release>\inuse\<pid>-<guid>.lock, open with no sharing and deleted on close), which
  Install-DeskcheckRelease.ps1 reads as the release in use. The release is the one the project's runner is of (its
  build stamp names it), read at each start, so the wrapper follows `deskcheck update switch` and `update rollback`; the
  release of the setup only when the stamp names none that is installed. A switch under way is waited for before the
  runner is copied.

  The Fleet section ("## Fleet", appended to gui-tests\AGENT-NOTES.md) names the wrapper and the gate's
  -TimeoutMinutes 120. A section already there is left alone, but for the run line an older setup wrote,
  which is replaced with today's lines; the file keeps its own line endings and byte-order mark.

  -Mode Show prints (schema deskcheck.fleet-wrapper/1)
    {"schema", "status": "written"|"write"|"differs", "wrapper", "notes", "renewal", "drops"}
  written: both are there as Write writes them; write: something is missing; differs: a wrapper of other text is
  there (Write replaces it). -Mode Write writes them and prints the same object, status written. Nothing here
  needs an administrator. "renewal" is what -Mode Renew would do (null from a clone). "drops" lists the source folders
  the wrapper there names when this call names none, as full paths, so that -SourceDir takes them back (several of them
  relative to the project where its path has a comma: a list is cut at every comma): written without them, the
  wrapper compares no build with its sources any more (Write lists what it dropped); [] otherwise.

  -Mode Renew, from a release, writes a wrapper that an older setup wrote again with today's text for this release and
  with the values it holds: the group, the source folders, their patterns and the build's files, taken as they stand
  (-Group, -SourceDir, -SourceFilter and -BuildFile are not read). It touches a text it knows and no other: 0.1.3's
  and 0.1.4's, and today's. It writes no notes and no wrapper where there is none. It prints
    {"schema", "renewal", "wrapper", "reason"}
  renewal: renewed; current (nothing to do); none (there is no wrapper); clone (it calls a Deskcheck clone's gate: it
  stays as it is); differs (changed by hand, or written by a release before 0.1.3: it stays as it is, and
  /deskcheck:lanes writes it anew); failed (it could not be written, "reason" says why: the old text stays; exit 1).
  Show says older where Renew would renew.

  Refused: no Deskcheck source, neither a clone nor an installed release (setup.no_deskcheck_source); with -Mode Write, a
  file to write that is a link or lies in a linked .deskcheck or gui-tests (setup.file_is_link: the write would change
  what the link leads to).
  Usage (2): a -SourceDir that is no folder or no path Windows takes, or a -SourceFilter or -BuildFile with no
  -SourceDir, or -Mode Renew from a clone.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Install-DeskcheckFleetWrapper.ps1 -ProjectRoot C:\work\my-app -Mode Write
#>
param(
    # The developer's project root.
    [string]$ProjectRoot = '',
    # The Deskcheck source, a clone or an unpacked release; default: as Find-DeskcheckSource (lib\SetupCommon.ps1) finds it.
    [string]$DeskcheckRoot = '',
    # Show, Write or Renew.
    [string]$Mode = 'Show',
    # The lane group the project's runs go to ([fleet.groups.<g>] of the machine file); empty = the default group.
    [string]$Group = '',
    # The folders of the application's sources, each relative to the project root or absolute; several as one comma
    # list. A folder inside the project's git repository is kept relative to it, so a run from another worktree
    # compares that worktree's sources. Empty = the wrapper names none and the gate compares no build.
    [string[]]$SourceDir = @(),
    # The name patterns of the source files (*.pas,*.dfm); several as one comma list. Empty = every file of the
    # folders (but those in bin, obj, node_modules and dot folders, which the gate never reads): right only where the
    # build writes nothing there, since a map file or a log newer than the exe is refused as a newer source.
    [string[]]$SourceFilter = @(),
    # The files the application's build writes, each a path or a wildcard relative to the exe's folder or absolute
    # (MyApp.exe,*.bpl); several as one comma list. They go to the gate as written: the build's time is that of the
    # newest file they match. Empty = the gate compares the exe alone.
    [string[]]$BuildFile = @()
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

if ($Mode -notin @('Show', 'Write', 'Renew')) { Exit-Usage "-Mode is Show, Write or Renew: '$Mode'" }
if (-not (Test-GroupName $Group)) { Exit-Usage "-Group is not a lane group name: '$Group'" }
if (-not $ProjectRoot -or -not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) { Exit-Usage "-ProjectRoot is not a folder: '$ProjectRoot'" }
$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).ProviderPath.TrimEnd('\')
$source = Find-DeskcheckSource $DeskcheckRoot $ProjectRoot
$clone = $source.root
if ($Mode -eq 'Renew' -and $source.kind -ne 'release') { Exit-Usage "-Mode Renew needs an installed release: $clone is a clone" }
# One string may hold several values: powershell -File hands a comma list over as one.
# A value that names a folder as it stands is one folder, comma or not (a path under "Contoso, Inc"), as the gate
# reads it. A value Windows takes as no path (a * or a " in it) is told so below, not thrown here.
function Get-SourceFolderPath([string]$Dir) {
    try {
        $full = $Dir.Trim().Replace('/', '\')
        if (-not [IO.Path]::IsPathRooted($full)) { $full = Join-Path $ProjectRoot $full }
        [IO.Path]::GetFullPath($full).TrimEnd('\')
    } catch { $null }
}
$sourceDirs = @($SourceDir | Where-Object { $_ } | ForEach-Object {
        $whole = Get-SourceFolderPath $_
        if ($_.Contains(',') -and $whole -and (Test-Path -LiteralPath $whole -PathType Container)) { $_ } else { $_.Split(',') }
    } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
$sourceFilters = @($SourceFilter | Where-Object { $_ } | ForEach-Object { $_.Split(',') } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
# A list with a path in it stays one value: a comma can be part of that path, and only the gate, which sees the files, can
# tell (Get-GuiFleetNewestBuildFile). A list of names, and of patterns that begin with a wildcard (*\*.resources.dll), is
# cut here, as every setup did: a wrapper that holds one still reads as written.
$buildFiles = @($BuildFile | Where-Object { $_ } |
    ForEach-Object { if ($_ -match '(^|,)\s*[^*?,\s][^,]*[\\/]|(^|,)\s*[\\/]') { $_ } else { $_.Split(',') } } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($buildFiles.Count -and -not $sourceDirs.Count) { Exit-Usage '-BuildFile needs -SourceDir: the build''s files are compared with the files of the source folders' }
if ($sourceFilters.Count -and -not $sourceDirs.Count) { Exit-Usage '-SourceFilter needs -SourceDir: the patterns narrow the files of the source folders' }

$wrapper = Join-Path $ProjectRoot '.deskcheck\deskcheck-fleet.ps1'
$notes = Join-Path $ProjectRoot 'gui-tests\AGENT-NOTES.md'
$gate = Join-Path $clone 'fleet\Deskcheck.Fleet\deskcheck-fleet.ps1'

# The wrapper's text: a template whose <main> and <relative> are this project's root and its folder inside its git
# repository, each as a PowerShell literal, and <gate> the gate it calls: a clone's as a literal, a release's as the
# variable the <release> lines set. <release>, <group> and <sources> are whole lines, or nothing. <finder> is the text of
# setup's own functions that find a program (lib\SetupCommon.ps1): one rule, and the wrapper stands on its own.
$template = @'
# .deskcheck\deskcheck-fleet.ps1 - this project's way into the Deskcheck fleet, written by the setup skill
# (Install-DeskcheckFleetWrapper.ps1). It holds this machine's paths: .deskcheck\ is git-ignored.
# Every argument goes to the Deskcheck release's (or clone's) deskcheck-fleet.ps1, with the project and its runner;
# its exit code comes back.
# Run from a git worktree of this project's repository (by this file's full path), it runs that worktree's tests.
# A project that is no git repository is its own worktree.
$ErrorActionPreference = 'Stop'
$main = <main>
$relative = <relative>
$worktree = ''
$project = $main
# What git rev-parse answers in a folder, or '' when it fails there. git writes a path in UTF-8, and "& git" would read it
# in the console's code page: a folder name outside that page came back as another name. git is taken from the absolute
# entries of PATH alone: a relative one leads into the folder this runs in, where the project may hold a git of its own.
<finder>
$git = @(Find-ProgramOnPath 'git')
$ask = {
    param([string]$Dir, [string]$What)
    try {
        $start = New-Object Diagnostics.ProcessStartInfo($git[0], "rev-parse $What")
        $start.WorkingDirectory = $Dir
        $start.UseShellExecute = $false
        $start.CreateNoWindow = $true
        $start.RedirectStandardOutput = $true
        $start.RedirectStandardError = $true
        $start.StandardOutputEncoding = [Text.Encoding]::UTF8
        $p = Invoke-WithProgramSearch { [Diagnostics.Process]::Start($start) }
        $quiet = $p.StandardError.ReadToEndAsync()
        $answer = $p.StandardOutput.ReadToEnd().Trim()
        $p.WaitForExit()
        if ($p.ExitCode -eq 0) { $answer } else { '' }
    } catch { '' }
}
# The repository a folder belongs to (its common git folder), or '' outside one.
$common = {
    param([string]$Dir)
    $c = & $ask $Dir '--git-common-dir'
    if (-not $c) { return '' }
    $path = $c.Replace('/', '\')
    if (-not [IO.Path]::IsPathRooted($path)) { $path = Join-Path $Dir $path }
    [IO.Path]::GetFullPath($path).TrimEnd('\')
}
if ($git.Count) {
    $repository = & $common $main
    if ($repository) {
        $here = (Get-Location).ProviderPath
        $from = if ((& $common $here) -eq $repository) { $here } else { $main }
        $worktree = (& $ask $from '--show-toplevel').Replace('/', '\')
        $project = if ($relative) { Join-Path $worktree $relative } else { $worktree }
    }
}
$bin = Join-Path $main '.deskcheck\bin'
$stamp = Join-Path $bin 'deskcheck.build.json'
$lease = $null
<release>
$fleetBin = Join-Path $project '.deskcheck\fleet-bin'
$tree = Join-Path $fleetBin 'Release\net9.0-windows'
# The gate pushes a bin tree laid out as a build leaves it, from inside the worktree; the setup's runner is
# published flat into .deskcheck\bin. The copy in that layout is made again whenever the runner's build stamp changes.
$copied = Join-Path $tree 'deskcheck.build.json'
if ((Test-Path -LiteralPath $stamp) -and (-not (Test-Path -LiteralPath $copied) -or
        [IO.File]::ReadAllText($stamp) -ne [IO.File]::ReadAllText($copied))) {
    # A linked .deskcheck leads to a folder that is not this project's: it is not emptied.
    foreach ($folder in (Split-Path -Parent $fleetBin), $fleetBin) {
        $item = Get-Item -LiteralPath $folder -Force -ErrorAction SilentlyContinue
        if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -and @('SymbolicLink', 'Junction') -contains $item.LinkType) {
            [Console]::Error.WriteLine("$folder is a link: the runner is not copied there. Put a folder in the link's place, then run again.")
            if ($lease) { $lease.Dispose() }
            exit 71
        }
    }
    try {
        if (Test-Path -LiteralPath $fleetBin) { Remove-Item -LiteralPath $fleetBin -Recurse -Force }
        New-Item -ItemType Directory -Force -Path $tree | Out-Null
        Copy-Item -Path (Join-Path $bin '*') -Destination $tree -Recurse -Force
    }
    catch {
        if ($lease) { $lease.Dispose() }
        throw
    }
}
$more = @{ ProjectRoot = $project; RunnerBin = $fleetBin }
# A caller's own -Worktree is kept: a second one fails to bind.
if (-not @($args | Where-Object { $_ -is [string] -and $_ -match '^-Worktree(:|$)' }).Count) {
    $more.Worktree = if ($worktree) { $worktree } else { $main }
}
<group>
<sources>
try { & <gate> @args @more }
finally { if ($lease) { $lease.Dispose() } }
exit $LASTEXITCODE
'@
# The lines of a release's wrapper; a clone's has none of them.
$releaseLines = if ($source.kind -eq 'release') {
    @'
# The release the project's runner is of: `deskcheck update` moves the runner to another one, and the gate goes with it.
# <own> is the release this file was written from; it is taken when the runner's stamp names none that is installed.
$find = {
    try {
        $made = [IO.File]::ReadAllText($stamp) | ConvertFrom-Json
        $version = if ($made.PSObject.Properties['source_kind'] -and $made.source_kind -eq 'release') { [string]$made.source_release } else { '' }
        if ($version -cmatch '^(?=.{1,64}\z)[0-9]([0-9A-Za-z.+-]*[0-9A-Za-z+-])?\z') {
            $named = Join-Path (Split-Path -Parent <own>) $version
            if (Test-Path -LiteralPath (Join-Path $named 'fleet\Deskcheck.Fleet\deskcheck-fleet.ps1') -PathType Leaf) { return $named }
        }
    } catch { }
    <own>
}
# While the gate runs, a lease tells Install-DeskcheckRelease.ps1 and `deskcheck update` that the release is in use: a
# file held open with no sharing, deleted when it is closed - also when this process is killed. The installer makes the
# inuse folder; the wrapper makes no folder, so a release an install has just moved aside is never made again here.
# A switch takes its lock first and then waits for the leases, so the lease comes first here and the look at that lock
# second: one of the two always sees the other. While a switch is under way the lease is dropped and the wrapper waits.
$switchLock = if ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA 'Deskcheck\update\locks\switch.lock' } else { '' }
$said = $false
while ($true) {
    $release = & $find
    $leases = Join-Path $release 'inuse'
    if (Test-Path -LiteralPath $leases -PathType Container) {
        try {
            $lease = New-Object IO.FileStream((Join-Path $leases ("$PID-" + [guid]::NewGuid().ToString('N') + '.lock')),
                [IO.FileMode]::CreateNew, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None, 1, [IO.FileOptions]::DeleteOnClose)
        } catch { $lease = $null }
    }
    $busy = $false
    if ($switchLock -and (Test-Path -LiteralPath $switchLock -PathType Leaf)) {
        try {
            $look = New-Object IO.FileStream($switchLock, [IO.FileMode]::Open, [IO.FileAccess]::Read, ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete), 1)
            $look.Dispose()
        } catch { $busy = Test-Path -LiteralPath $switchLock -PathType Leaf }
    }
    if (-not $busy) { break }
    if ($lease) { $lease.Dispose(); $lease = $null }
    if (-not $said) {
        [Console]::Error.WriteLine('fleet: an update of Deskcheck is under way; this run waits for it to end')
        $said = $true
    }
    Start-Sleep -Milliseconds 200
}
$gate = Join-Path $release 'fleet\Deskcheck.Fleet\deskcheck-fleet.ps1'

'@
} else { '' }
$relative = ''
$top = $null
$git = @(Find-ProgramOnPath 'git')
if ($git.Count) {
    try {
        $r = Invoke-NativeCapture $git[0] @('rev-parse', '--show-toplevel') $ProjectRoot 0 ([Text.Encoding]::UTF8)
        if ($r.exit -eq 0) { $top = $r.out.Trim() }
    } catch { $top = $null }
}
if ($top) {
    $topPath = [IO.Path]::GetFullPath("$top".Replace('/', '\')).TrimEnd('\')
    if ($ProjectRoot.Length -gt $topPath.Length) { $relative = $ProjectRoot.Substring($topPath.Length + 1) }
}
$sourceRoot = if ($top) { $topPath } else { $ProjectRoot }

# The lines that hold the project's values, <v> for a value or a list of them; 0.1.3 and 0.1.4 wrote the same ones. A
# caller's own -DefaultGroup, -SourceDir, -SourceFilter or -BuildFile is kept: a second one fails to bind.
# The project's group goes to the gate as -DefaultGroup, never as -Group: the gate decides at run time
# from the checkout it runs, so a project that pins a group in its deskcheck.toml ([fleet] group) - in this checkout
# or a worktree - runs on the pin, and a -Fleet run's lanes pick the group.
# The application's source folders go as -SourceDir, each inside the repository relative to its root (the wrapper joins
# it to the worktree it runs, so a worktree's run compares that worktree's sources), any other as its full path.
$caller = { param([string]$Name) 'if (-not @($args | Where-Object { $_ -is [string] -and $_ -match ''^-' + $Name + '(:|$)'' }).Count) ' }
$ValueLines = @{
    group      = (& $caller 'DefaultGroup') + '{ $more.DefaultGroup = <v> }' + "`n"
    sourceRoot = '# Where the application''s sources are: the gate refuses (71) an application build older than the newest of them.' + "`n" +
        '$sourceRoot = if ($worktree) { $worktree } else { <v> }' + "`n"
    sources    = (& $caller 'SourceDir') + '{ $more.SourceDir = @(@(<v>' +
        ') | ForEach-Object { if ([IO.Path]::IsPathRooted($_)) { $_ } else { [IO.Path]::GetFullPath((Join-Path $sourceRoot $_)).TrimEnd(''\'') } }) }' + "`n"
    filters    = (& $caller 'SourceFilter') + '{ $more.SourceFilter = @(<v>) }' + "`n"
    builds     = '# The files the application''s build writes: the newest of them is the build the sources are compared with.' + "`n" +
        (& $caller 'BuildFile') + '{ $more.BuildFile = @(<v>) }' + "`n"
}
function Join-Literals([string[]]$Values) { ($Values | ForEach-Object { ConvertTo-Literal $_ }) -join ', ' }

# The wrapper's text for these values, each as the wrapper keeps it. The project's folder inside its repository and the
# folder its sources are relative to are git's answer, or what Renew hands over.
function Get-WrapperText([string]$GroupName, [string[]]$Sources, [string[]]$Filters, [string[]]$Builds,
    [string]$Relative = $script:relative, [string]$SourceRoot = $script:sourceRoot) {
    $groupLine = if ($GroupName) { $ValueLines.group.Replace('<v>', (ConvertTo-Literal $GroupName)) } else { '' }
    $sourceLines = ''
    if (@($Sources).Count) {
        $sourceLines = $ValueLines.sourceRoot.Replace('<v>', (ConvertTo-Literal $sourceRoot)) + $ValueLines.sources.Replace('<v>', (Join-Literals $Sources))
        if (@($Filters).Count) { $sourceLines += $ValueLines.filters.Replace('<v>', (Join-Literals $Filters)) }
        if (@($Builds).Count) { $sourceLines += $ValueLines.builds.Replace('<v>', (Join-Literals $Builds)) }
    }
    $gateWord = if ($source.kind -eq 'release') { '$gate' } else { ConvertTo-Literal $gate }
    $made = (Get-Form).Replace('<values>', $groupLine + $sourceLines).Replace('<own>', (ConvertTo-Literal $clone)).Replace('<main>', (ConvertTo-Literal $ProjectRoot)).Replace(
        '<relative>', (ConvertTo-Literal $relative)).Replace('<gate>', $gateWord)
    $made.Replace("`n", "`r`n")
}

# The text with its places still open and LF line ends: <values> stands where the group's and the sources' lines go.
function Get-Form {
    $lines = ($template -split "`r?`n") -join "`n"
    $finder = @('Get-PathFolders', 'Find-ProgramOnPath', 'Invoke-WithProgramSearch' | ForEach-Object { (Get-Command $_ -CommandType Function).ScriptBlock.Ast.Extent.Text }) -join "`n"
    $lines = $lines.Replace('<finder>', $finder.Replace("`r`n", "`n"))
    $lines.Replace("<release>`n", (($releaseLines -split "`r?`n") -join "`n")).Replace("<group>`n<sources>`n", '<values>') + "`n"
}

# The SHA-256 of the form that 0.1.3's and 0.1.4's setup wrote from a release (UTF-8, LF line ends).
$OldForm = '584a071d6fd4b93bad3c03d67a66646a803854394790cf616b1ea7d1906b1566'
$Literal = "'(?:[^'\n]|'')*'"

# What a wrapper's text is: kind release, with the values it holds; clone; or differs, a text no setup from 0.1.3 on wrote.
function Read-Wrapper([string]$Text) {
    $differs = [pscustomobject]@{ kind = 'differs' }
    $form = $Text.Replace("`r`n", "`n")
    $call = [regex]::Match($form, "(?m)^try \{ & (?<gate>$Literal|\`$gate) @args @more \}`$")
    if (-not $call.Success) { return $differs }
    $leases = [regex]::Match($form, "(?m)^\`$leases = (?<v>$Literal)`$")
    $old = $call.Groups['gate'].Value -ne '$gate'
    if ($old) {
        $called = ConvertFrom-Literal $call.Groups['gate'].Value -Old
        if (-not $leases.Success -or $leases.Groups['v'].Value -eq "''") {
            # A clone's, of whatever age or state: no lease, and the folder it calls is no release.
            $root = $called
            foreach ($level in 1..3) { if ($root) { $root = Split-Path -Parent $root } }
            if (-not $root -or -not (Test-DeskcheckRelease $root)) { return [pscustomobject]@{ kind = 'clone' } }
            return $differs
        }
        $release = Split-Path -Parent (ConvertFrom-Literal $leases.Groups['v'].Value -Old)
        if ($called -ne (Join-Path $release 'fleet\Deskcheck.Fleet\deskcheck-fleet.ps1')) { return $differs }
    }
    # Every value taken out, what is left must be a form a setup wrote, to the character.
    $one = { param([string]$Line, [string]$Name) [regex]::Escape($ValueLines.$Line).Replace('<v>', "(?<$Name>$Literal(?:, $Literal)*)") }
    $lines = '(?:' + (& $one 'group' 'group') + ')?(?:' + (& $one 'sourceRoot' 'root') + (& $one 'sources' 'sources') +
        '(?:' + (& $one 'filters' 'filters') + ')?(?:' + (& $one 'builds' 'builds') + ')?)?'
    $values = [regex]::Match($form, "(?<=\n\}\n)(?<all>$lines)(?=# While the gate runs, a lease tells Install-DeskcheckRelease\.ps1 that |try \{ & )")
    if (-not $values.Success) { return $differs }
    $form = $form.Remove($values.Index, $values.Length).Insert($values.Index, '<values>')
    $inside = [regex]::Match($form, "(?m)^\`$relative = (?<v>$Literal)`$")
    $places = @(@("(?m)^\`$main = $Literal`$", '$$main = <main>'), @("(?m)^\`$relative = $Literal`$", '$$relative = <relative>'))
    if ($old) { $places += @(@("(?m)^\`$leases = $Literal`$", '$$leases = <leases>'), @("(?m)^try \{ & $Literal @args", 'try { & <gate> @args')) }
    foreach ($place in $places) { $form = ([regex]$place[0]).Replace($form, $place[1], 1) }
    if (-not $old) {
        # The release it was written from, which today's text names more than once.
        $own = [regex]::Match($form, "\(Split-Path -Parent (?<v>$Literal)\)")
        if ($own.Success) { $form = $form.Replace($own.Groups['v'].Value, '<own>') }
    }
    if ($old) {
        $sha = [Security.Cryptography.SHA256]::Create()
        try { $hash = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($form))).Replace('-', '').ToLowerInvariant() } finally { $sha.Dispose() }
        if ($hash -ne $OldForm) { return $differs }
    } elseif ($form -cne (Get-Form).Replace('<gate>', '$gate')) { return $differs }
    $read = { param([string]$Name) @([regex]::Matches($values.Groups[$Name].Value, $Literal) | ForEach-Object { ConvertFrom-Literal $_.Value -Old:$old }) }
    [pscustomobject]@{ kind = 'release'; relative = ConvertFrom-Literal $inside.Groups['v'].Value -Old:$old; group = [string](& $read 'group'); sources = @(& $read 'sources'); filters = @(& $read 'filters'); builds = @(& $read 'builds') }
}

# What Renew does with the wrapper that is there, and the text it writes.
function Get-Renewal {
    if (-not (Test-Path -LiteralPath $wrapper -PathType Leaf)) { return [pscustomobject]@{ renewal = 'none'; text = $null } }
    $now = [IO.File]::ReadAllText($wrapper)
    $read = Read-Wrapper $now
    if ($read.kind -ne 'release') { return [pscustomobject]@{ renewal = $read.kind; text = $null } }
    $folders = @{}
    if (-not $top -and $read.relative) {
        # No answer from git (not on PATH, or it refuses the folder) says nothing about the repository: the wrapper's own
        # folder counts. A project that is no longer in that folder has no known one, so its wrapper stays.
        $tail = '\' + $read.relative
        if (-not $ProjectRoot.EndsWith($tail, [StringComparison]::OrdinalIgnoreCase)) { return [pscustomobject]@{ renewal = 'differs'; text = $null } }
        $folders = @{ Relative = $read.relative; SourceRoot = $ProjectRoot.Substring(0, $ProjectRoot.Length - $tail.Length) }
    }
    $next = Get-WrapperText $read.group $read.sources $read.filters $read.builds @folders
    [pscustomobject]@{ renewal = if ($now -ceq $next) { 'current' } else { 'older' }; text = $next }
}

# With a byte-order mark: Windows PowerShell 5.1 reads a script without one as ANSI, and the paths in it may hold any character.
function Write-Wrapper([string]$Text) {
    $encoding = New-Object Text.UTF8Encoding($true)
    Write-WholeFile $wrapper ([byte[]]($encoding.GetPreamble() + $encoding.GetBytes($Text)))
}

if ($Mode -eq 'Renew') {
    $reason = $null
    try {
        $renewal = Get-Renewal
        $did = $renewal.renewal
        if ($did -eq 'older') {
            $link = Get-LinkPart $ProjectRoot '.deskcheck/deskcheck-fleet.ps1'
            if ($link) { throw "$link in $ProjectRoot is a link, so the write would change what the link leads to" }
            Write-Wrapper $renewal.text
            $did = 'renewed'
        }
    } catch { $did = 'failed'; $reason = $_.Exception.Message }
    ConvertTo-AsciiJson (ConvertTo-Json -Compress -InputObject ([ordered]@{ schema = 'deskcheck.fleet-wrapper/1'; renewal = $did; wrapper = $wrapper; reason = $reason }))
    if ($did -eq 'failed') { exit 1 }
    exit 0
}

$kept = @()
foreach ($dir in $sourceDirs) {
    $full = Get-SourceFolderPath $dir
    if (-not $full) { Exit-Usage "-SourceDir is not a path Windows takes: '$dir'" }
    if (-not (Test-Path -LiteralPath $full -PathType Container)) { Exit-Usage "-SourceDir is not a folder: '$dir' ($full)" }
    if ($full.Equals($sourceRoot, [StringComparison]::OrdinalIgnoreCase)) { $kept += '.' }
    elseif ($full.StartsWith($sourceRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { $kept += $full.Substring($sourceRoot.Length + 1) }
    else { $kept += $full }
}
$text = Get-WrapperText $Group $kept $sourceFilters $buildFiles

$section = @"
## Fleet

GUI work of this machine runs in the fleet's VMs, through this machine's wrapper of the gate,
``.deskcheck\deskcheck-fleet.ps1`` (git-ignored; it passes every argument on, with this project and its runner):

- ``.deskcheck\deskcheck-fleet.ps1 -Health`` before queueing a run;
- ``.deskcheck\deskcheck-fleet.ps1 -Arguments 'run suite <name>' -TimeoutMinutes 120`` for a run (the gate's
  time-out bounds the suite, not the wait for a lane); ``-Arguments 'run case <name>'`` for one case.
  One ``-Arguments`` string is split at its spaces: for a name with a space give the array,
  ``-Arguments 'run','case','my case'``, each word its own string - only when the wrapper is called inside
  PowerShell (``& .\.deskcheck\deskcheck-fleet.ps1 ...``), not through ``powershell -File``.
- A run whose ``push`` line names ``-SealPush`` pushes those files again on every run: after its report, offer
  the developer once to seal them into the lanes' checkpoint, ``.deskcheck\deskcheck-fleet.ps1 -SealPush``
  (every lane of the group, one line per lane; no runner arguments; exit 0 when every lane was sealed, 1 when
  any was not, a busy lane included), and run it on a yes.
"@
$section = ($section -split "`r?`n") -join "`r`n"

# The run line an older setup wrote: its positional 'run' is the gate's own subcommand, so the runner
# got 'suite <name>' and printed its usage (exit 2). A notes file that still holds it gets the line of today.
$oldRunLine = '- `.deskcheck\deskcheck-fleet.ps1 run suite <name> -TimeoutMinutes 120` for a run (the gate''s time-out bounds' +
    "`r`n" + '  the suite, not the wait for a lane).'
$newRunLine = ($section -split "`r`n" | Select-Object -Skip 6) -join "`r`n"

function Test-NotesSection {
    (Test-Path -LiteralPath $notes -PathType Leaf) -and ([IO.File]::ReadAllText($notes) -match '(?m)^## Fleet\s*$')
}
function Test-OldRunLine {
    (Test-Path -LiteralPath $notes -PathType Leaf) -and
        ([IO.File]::ReadAllText($notes) -replace "`r`n", "`n").Contains(($oldRunLine -replace "`r`n", "`n"))
}
function Get-Status {
    $haveWrapper = Test-Path -LiteralPath $wrapper -PathType Leaf
    if ($haveWrapper -and [IO.File]::ReadAllText($wrapper) -ne $text) { return 'differs' }
    if ($haveWrapper -and (Test-NotesSection) -and -not (Test-OldRunLine)) { return 'written' }
    'write'
}

# The source folders of the wrapper there that the text to write has no line for, read before Write replaces it. Its line
# is the same in every wrapper a setup wrote, a clone's included. It keeps them relative to the repository, but -SourceDir
# is read relative to the project, which can be a folder below it: so each is told in full. With no answer from git the
# repository is the folder the wrapper itself falls back to.
$drops = @()
if (-not $kept.Count -and (Test-Path -LiteralPath $wrapper -PathType Leaf)) {
    $named = [regex]::Match([IO.File]::ReadAllText($wrapper), "\`$more\.SourceDir = @\(@\((?<v>$Literal(?:, $Literal)*)\)")
    $from = $sourceRoot
    $fallback = [regex]::Match([IO.File]::ReadAllText($wrapper), "(?m)^\`$sourceRoot = if \(\`$worktree\) \{ \`$worktree \} else \{ (?<v>$Literal) \}")
    if (-not $top -and $fallback.Success) { $from = ConvertFrom-Literal $fallback.Groups['v'].Value }
    if ($named.Success) { $drops = @([regex]::Matches($named.Groups['v'].Value, $Literal) | ForEach-Object { ConvertFrom-Literal $_.Value } |
                ForEach-Object { if ([IO.Path]::IsPathRooted($_)) { $_ } else { [IO.Path]::GetFullPath((Join-Path $from $_)).TrimEnd('\') } }) }
}

if ($Mode -eq 'Write') {
    $utf8 = New-Object Text.UTF8Encoding($false)
    $writes = @('.deskcheck/deskcheck-fleet.ps1')
    if (-not (Test-NotesSection) -or (Test-OldRunLine)) { $writes += 'gui-tests/AGENT-NOTES.md' }
    Assert-NoLink $ProjectRoot $writes
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $wrapper) | Out-Null
    if (-not (Test-Path -LiteralPath $wrapper -PathType Leaf) -or [IO.File]::ReadAllText($wrapper) -ne $text -or
        [IO.File]::ReadAllBytes($wrapper)[0] -ne 0xEF) {
        Write-Wrapper $text
    }
    if (-not (Test-NotesSection)) {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $notes) | Out-Null
        $old = if (Test-Path -LiteralPath $notes -PathType Leaf) { [IO.File]::ReadAllText($notes) } else { '' }
        $glue = if (-not $old) { '' } elseif ($old -match "(\r?\n){2}$") { '' } elseif ($old -match "\r?\n$") { "`r`n" } else { "`r`n`r`n" }
        [IO.File]::WriteAllText($notes, $old + $glue + $section + "`r`n", $utf8)
    } elseif (Test-OldRunLine) {
        # Only the old line is replaced, in the raw text: the file keeps its own line endings and byte-order mark.
        # A file whose old line has the other line ending than the rest is read as it stands.
        $bytes = [IO.File]::ReadAllBytes($notes)
        $bom = $bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF
        $old = [IO.File]::ReadAllText($notes)
        $oldLf = $oldRunLine -replace "`r`n", "`n"
        $newLf = $newRunLine -replace "`r`n", "`n"
        $new = if ($old.Contains($oldRunLine)) { $old.Replace($oldRunLine, $newRunLine) }
               elseif ($old.Contains($oldLf)) { $old.Replace($oldLf, $newLf) }
               else { ($old -replace "`r`n", "`n").Replace($oldLf, $newLf) }
        [IO.File]::WriteAllText($notes, $new, (New-Object Text.UTF8Encoding($bom)))
    }
}

$out = [ordered]@{ schema = 'deskcheck.fleet-wrapper/1'; status = (Get-Status); wrapper = $wrapper; notes = $notes
    renewal = if ($source.kind -eq 'release') { (Get-Renewal).renewal } else { $null }
    drops = $drops }
ConvertTo-AsciiJson (ConvertTo-Json -Compress -InputObject $out)
exit 0
