<#
.SYNOPSIS
  Writes the project's way into the fleet: .deskcheck\deskcheck-fleet.ps1, and a Fleet section in
  gui-tests\AGENT-NOTES.md that names it. Exit 0 shown or written; 1 refused; 2 usage.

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
  Install-DeskcheckRelease.ps1 reads as the release in use.

  The Fleet section ("## Fleet", appended to gui-tests\AGENT-NOTES.md) names the wrapper and the gate's
  -TimeoutMinutes 120. A section already there is left alone, but for the run line an older setup wrote,
  which is replaced with today's lines; the file keeps its own line endings and byte-order mark.

  -Mode Show prints (schema deskcheck.fleet-wrapper/1)
    {"schema", "status": "written"|"write"|"differs", "wrapper", "notes"}
  written: both are there as Write writes them; write: something is missing; differs: a wrapper of other text is
  there (Write replaces it). -Mode Write writes them and prints the same object, status written. Nothing here
  needs an administrator.

  Refused: no Deskcheck source, neither a clone nor an installed release (setup.no_deskcheck_source).
  Usage (2): a -SourceDir that is no folder or no path Windows takes, or a -SourceFilter or -BuildFile with no
  -SourceDir.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Install-DeskcheckFleetWrapper.ps1 -ProjectRoot C:\work\my-app -Mode Write
#>
param(
    # The developer's project root.
    [string]$ProjectRoot = '',
    # The Deskcheck source, a clone or an unpacked release; default: as Find-DeskcheckSource (lib\SetupCommon.ps1) finds it.
    [string]$DeskcheckRoot = '',
    # Show or Write.
    [string]$Mode = 'Show',
    # The lane group the project's runs go to ([fleet.groups.<g>] of the machine file); empty = the default group.
    [string]$Group = '',
    # The folders of the application's sources, each relative to the project root or absolute; several as one comma
    # list. A folder inside the project's git repository is kept relative to it, so a run from another worktree
    # compares that worktree's sources. Empty = the wrapper names none and the gate compares no build.
    [string[]]$SourceDir = @(),
    # The name patterns of the source files (*.pas,*.dfm); several as one comma list. Empty = every file of the
    # folders (but those in bin, obj, node_modules and dot folders, which the gate never reads).
    [string[]]$SourceFilter = @(),
    # The files the application's build writes, each a path or a wildcard relative to the exe's folder or absolute
    # (MyApp.exe,*.bpl); several as one comma list. They go to the gate as written: the build's time is that of the
    # newest file they match. Empty = the gate compares the exe alone.
    [string[]]$BuildFile = @()
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

if ($Mode -notin @('Show', 'Write')) { Exit-Usage "-Mode is Show or Write: '$Mode'" }
if (-not (Test-GroupName $Group)) { Exit-Usage "-Group is not a lane group name: '$Group'" }
if (-not $ProjectRoot -or -not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) { Exit-Usage "-ProjectRoot is not a folder: '$ProjectRoot'" }
$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).ProviderPath.TrimEnd('\')
$source = Find-DeskcheckSource $DeskcheckRoot $ProjectRoot
$clone = $source.root
# A release's wrapper holds a lease in <release>\inuse while its gate runs (Install-DeskcheckRelease.ps1 refuses to
# replace a release in use); a clone gets none.
$leaseDir = if ($source.kind -eq 'release') { Join-Path $clone 'inuse' } else { '' }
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
$buildFiles = @($BuildFile | Where-Object { $_ } | ForEach-Object { $_.Split(',') } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($buildFiles.Count -and -not $sourceDirs.Count) { Exit-Usage '-BuildFile needs -SourceDir: the build''s files are compared with the files of the source folders' }
if ($sourceFilters.Count -and -not $sourceDirs.Count) { Exit-Usage '-SourceFilter needs -SourceDir: the patterns narrow the files of the source folders' }

$wrapper = Join-Path $ProjectRoot '.deskcheck\deskcheck-fleet.ps1'
$notes = Join-Path $ProjectRoot 'gui-tests\AGENT-NOTES.md'
$gate = Join-Path $clone 'fleet\Deskcheck.Fleet\deskcheck-fleet.ps1'

function ConvertTo-Literal([string]$Text) { "'" + $Text.Replace("'", "''") + "'" }

# The wrapper's text: a template whose <main>, <relative>, <gate> and <leases> are this project's root, its folder
# inside its git repository, the Deskcheck source's gate (a release or a clone) and the release's lease folder ('' for
# a clone), each as a PowerShell literal; <group> and <sources> are whole lines, or nothing.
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
# The repository a folder belongs to (its common git folder), or '' outside one.
$common = {
    param([string]$Dir)
    $ErrorActionPreference = 'Continue'
    $c = & git -C $Dir rev-parse --git-common-dir 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $c) { return '' }
    $path = "$c".Replace('/', '\')
    if (-not [IO.Path]::IsPathRooted($path)) { $path = Join-Path $Dir $path }
    [IO.Path]::GetFullPath($path).TrimEnd('\')
}
if (Get-Command git -ErrorAction SilentlyContinue) {
    $repository = & $common $main
    if ($repository) {
        $here = (Get-Location).ProviderPath
        $from = if ((& $common $here) -eq $repository) { $here } else { $main }
        $worktree = "$(& git -C $from rev-parse --show-toplevel)".Replace('/', '\')
        $project = if ($relative) { Join-Path $worktree $relative } else { $worktree }
    }
}
$bin = Join-Path $main '.deskcheck\bin'
$fleetBin = Join-Path $project '.deskcheck\fleet-bin'
$tree = Join-Path $fleetBin 'Release\net9.0-windows'
# The gate pushes a bin tree laid out as a build leaves it, from inside the worktree; the setup's runner is
# published flat into .deskcheck\bin. The copy in that layout is made again whenever the runner's build stamp changes.
$stamp = Join-Path $bin 'deskcheck.build.json'
$copied = Join-Path $tree 'deskcheck.build.json'
if ((Test-Path -LiteralPath $stamp) -and (-not (Test-Path -LiteralPath $copied) -or
        [IO.File]::ReadAllText($stamp) -ne [IO.File]::ReadAllText($copied))) {
    if (Test-Path -LiteralPath $fleetBin) { Remove-Item -LiteralPath $fleetBin -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $tree | Out-Null
    Copy-Item -Path (Join-Path $bin '*') -Destination $tree -Recurse -Force
}
$more = @{ ProjectRoot = $project; RunnerBin = $fleetBin }
# A caller's own -Worktree is kept: a second one fails to bind.
if (-not @($args | Where-Object { $_ -is [string] -and $_ -match '^-Worktree(:|$)' }).Count) {
    $more.Worktree = if ($worktree) { $worktree } else { $main }
}
<group>
<sources>
# While the gate runs, a lease tells Install-DeskcheckRelease.ps1 that the release is in use: a file held open with no
# sharing, deleted when it is closed - also when this process is killed. The installer makes the inuse folder; the
# wrapper makes no folder, so a release an install has just moved aside is never made again here.
$leases = <leases>
$lease = $null
if ($leases -and (Test-Path -LiteralPath $leases -PathType Container)) {
    try {
        $lease = New-Object IO.FileStream((Join-Path $leases ("$PID-" + [guid]::NewGuid().ToString('N') + '.lock')),
            [IO.FileMode]::CreateNew, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None, 1, [IO.FileOptions]::DeleteOnClose)
    } catch { $lease = $null }
}
try { & <gate> @args @more }
finally { if ($lease) { $lease.Dispose() } }
exit $LASTEXITCODE
'@
$relative = ''
$top = $null
if (Get-Command git -ErrorAction SilentlyContinue) {
    $saved = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $top = & git -C $ProjectRoot rev-parse --show-toplevel 2>$null
    if ($LASTEXITCODE -ne 0) { $top = $null }
    $ErrorActionPreference = $saved
}
if ($top) {
    $topPath = [IO.Path]::GetFullPath("$top".Replace('/', '\')).TrimEnd('\')
    if ($ProjectRoot.Length -gt $topPath.Length) { $relative = $ProjectRoot.Substring($topPath.Length + 1) }
}
# The application's source folders go to the gate as -SourceDir, each inside the repository relative to its root (the
# wrapper joins it to the worktree it runs, so a worktree's run compares that worktree's sources), any other as its
# full path. A caller's own -SourceDir, -SourceFilter or -BuildFile is kept: a second one fails to bind.
$sourceLines = ''
if ($sourceDirs.Count) {
    $sourceRoot = if ($top) { [IO.Path]::GetFullPath("$top".Replace('/', '\')).TrimEnd('\') } else { $ProjectRoot }
    $kept = @()
    foreach ($dir in $sourceDirs) {
        $full = Get-SourceFolderPath $dir
        if (-not $full) { Exit-Usage "-SourceDir is not a path Windows takes: '$dir'" }
        if (-not (Test-Path -LiteralPath $full -PathType Container)) { Exit-Usage "-SourceDir is not a folder: '$dir' ($full)" }
        if ($full.Equals($sourceRoot, [StringComparison]::OrdinalIgnoreCase)) { $kept += '.' }
        elseif ($full.StartsWith($sourceRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { $kept += $full.Substring($sourceRoot.Length + 1) }
        else { $kept += $full }
    }
    $caller = { param([string]$Name) 'if (-not @($args | Where-Object { $_ -is [string] -and $_ -match ''^-' + $Name + '(:|$)'' }).Count) ' }
    $sourceLines = '# Where the application''s sources are: the gate refuses (71) an application build older than the newest of them.' + "`n" +
        '$sourceRoot = if ($worktree) { $worktree } else { ' + (ConvertTo-Literal $sourceRoot) + ' }' + "`n" +
        (& $caller 'SourceDir') + '{ $more.SourceDir = @(@(' + (($kept | ForEach-Object { ConvertTo-Literal $_ }) -join ', ') +
        ') | ForEach-Object { if ([IO.Path]::IsPathRooted($_)) { $_ } else { [IO.Path]::GetFullPath((Join-Path $sourceRoot $_)).TrimEnd(''\'') } }) }' + "`n"
    if ($sourceFilters.Count) {
        $sourceLines += (& $caller 'SourceFilter') + '{ $more.SourceFilter = @(' + (($sourceFilters | ForEach-Object { ConvertTo-Literal $_ }) -join ', ') + ') }' + "`n"
    }
    if ($buildFiles.Count) {
        $sourceLines += '# The files the application''s build writes: the newest of them is the build the sources are compared with.' + "`n" +
            (& $caller 'BuildFile') + '{ $more.BuildFile = @(' + (($buildFiles | ForEach-Object { ConvertTo-Literal $_ }) -join ', ') + ') }' + "`n"
    }
}
$template = $template.Replace("<sources>`n", $sourceLines).Replace("<sources>`r`n", $sourceLines)
# The project's group goes to the gate as -DefaultGroup, never as -Group: the gate decides at run time
# from the checkout it runs, so a project that pins a group in its deskcheck.toml ([fleet] group) - in this checkout
# or a worktree - runs on the pin, and a -Fleet run's lanes pick the group. A caller's own -DefaultGroup is kept: a
# second one fails to bind.
$groupLine = if ($Group) { 'if (-not @($args | Where-Object { $_ -is [string] -and $_ -match ''^-DefaultGroup(:|$)'' }).Count) { $more.DefaultGroup = ' + (ConvertTo-Literal $Group) + " }`n" } else { '' }
$template = $template.Replace("<group>`n", $groupLine).Replace("<group>`r`n", $groupLine)
$text = $template.Replace('<main>', (ConvertTo-Literal $ProjectRoot)).Replace('<relative>', (ConvertTo-Literal $relative)).Replace('<gate>', (ConvertTo-Literal $gate)).Replace('<leases>', (ConvertTo-Literal $leaseDir))
$text = ($text -split "`r?`n") -join "`r`n"
$text += "`r`n"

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

if ($Mode -eq 'Write') {
    $utf8 = New-Object Text.UTF8Encoding($false)
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $wrapper) | Out-Null
    # With a byte-order mark: Windows PowerShell 5.1 reads a script without one as ANSI, and the paths in it may
    # hold any character.
    if (-not (Test-Path -LiteralPath $wrapper -PathType Leaf) -or [IO.File]::ReadAllText($wrapper) -ne $text -or
        [IO.File]::ReadAllBytes($wrapper)[0] -ne 0xEF) {
        [IO.File]::WriteAllText($wrapper, $text, (New-Object Text.UTF8Encoding($true)))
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

$out = [ordered]@{ schema = 'deskcheck.fleet-wrapper/1'; status = (Get-Status); wrapper = $wrapper; notes = $notes }
ConvertTo-AsciiJson (ConvertTo-Json -Compress -InputObject $out)
exit 0
