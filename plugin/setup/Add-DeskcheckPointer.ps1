<#
.SYNOPSIS
  Adds the Deskcheck pointer section to a project's agent instruction files, after showing the change.
  Exit 0 shown, written or already set up; 1 refused; 2 usage.

.DESCRIPTION
  Files considered, in the project root: CLAUDE.md and AGENTS.md, and GEMINI.md and
  .github\copilot-instructions.md where they exist. Each gets one short section between the lines
  <!-- deskcheck:begin --> and <!-- deskcheck:end --> that points to the kit's lessons at the release of
  this plugin (its .claude-plugin\plugin.json). Everything outside the markers stays byte for byte as it
  was, the byte-order mark and the line endings included: files are read and written only as bytes.

  Plan, per file:
    import-skip    a line outside a fenced block that is @<file> or @./<file> for one of the four files, and
                   following such imports reaches a file that has or gets the section: no section here. An
                   import of a missing file, or a loop of imports, is no import: the loop's first file (in
                   the order above) gets the section, and the others still import it
    none           the current section is there (line endings ignored)
    replace        a section that differs: only the lines between the markers change, shown as a difference
    add            no section: it goes after the last byte, in the file's line ending (the first one found;
                   CRLF when there is none) and byte-order mark; a file that ends without a line break gets
                   one first (adds_final_newline)
    create         AGENTS.md is missing: a new file holding only the section, UTF-8 without a byte-order
                   mark, CRLF
    create-import  CLAUDE.md is missing: a new file holding only @AGENTS.md
  A UTF-8 byte-order mark is no part of line 1: an import or a begin marker there counts.
  Refused (nothing is written): two begin markers, or a begin without an end (setup.malformed_section); a
  file the plan writes that is read-only or cannot be opened for writing (setup.file_not_writable); a file
  in UTF-16 or with a NUL byte (setup.file_not_utf8).

  -Mode Show prints the plan as one JSON object (schema deskcheck.pointer-plan/1) and writes nothing. Each
  file entry has `ignored`: true when `git check-ignore` in the project root says git ignores the file (a
  section written there never reaches the repository); false outside a git repository or without git.
  -Mode Write writes the plan when every planned file still has the hash -Expect gives for it, and prints
  one JSON object on stdout (schema deskcheck.pointer-write/1: status written or set-up, and the written
  files as {file, added_line_break}); the human text goes to stderr.
  -Mode Console (the default) shows the plan, asks, and writes it on y or yes.

  Exit codes: 0 Show printed a plan, Write or Console wrote it, or the project is already set up; 1 a
  refusal (the envelope {"code", "message", "details"} on stderr); 2 a usage error.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Add-DeskcheckPointer.ps1 -ProjectRoot C:\work\my-app -Mode Show
#>
param(
    # The project's root; default the current folder.
    [string]$ProjectRoot = '',
    # Console, Show or Write.
    [string]$Mode = 'Console',
    # One <file>=<hash> per planned file, as Show printed them; one comma-separated string is split.
    [string[]]$Expect = @()
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

$Begin = '<!-- deskcheck:begin -->'
$End = '<!-- deskcheck:end -->'
$Files = @('CLAUDE.md', 'AGENTS.md', 'GEMINI.md', '.github/copilot-instructions.md')
$Optional = @('GEMINI.md', '.github/copilot-instructions.md')
# Latin-1 maps every byte to one character and back: the file's text is searched and spliced as characters
# with no decoding loss, so every byte outside the markers is kept. The section itself is ASCII.
$Latin1 = [Text.Encoding]::GetEncoding(28591)
$Utf8 = New-Object Text.UTF8Encoding $false

function Get-Release {
    $manifest = Join-Path $PSScriptRoot '..\.claude-plugin\plugin.json'
    try { $version = ([IO.File]::ReadAllText($manifest) | ConvertFrom-Json).version }
    catch { $version = $null }
    if (-not $version) {
        Write-Envelope 'setup.no_manifest' "the plugin's plugin.json cannot be read or names no version"
        exit 1
    }
    [string]$version
}

function Get-Section([string]$Release) {
    # LF here; each plan converts it to the file's line ending.
    @(
        $Begin
        '## Deskcheck'
        ''
        'This project tests its desktop application with Deskcheck.'
        ''
        '- Lessons for AI agents, one folder per agent step (`lessons-*`):'
        "  https://github.com/Deskcheck/claude-plugin/tree/v$Release/plugin/skills"
        '  The same files are in the installed Deskcheck plugin, in its `skills` folder.'
        '- GUI work (a run, a recording, a catalogue capture, a check, a UIA dump, starting the application) runs in the'
        '  fleet VM once this machine has a fleet readiness record. Claude Code enforces this through the Deskcheck plugin;'
        '  other agents follow it from the lessons.'
        $End
    ) -join "`n"
}

function Get-Hash([byte[]]$Bytes) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { 'sha256:' + (($sha.ComputeHash($Bytes) | ForEach-Object { $_.ToString('x2') }) -join '') }
    finally { $sha.Dispose() }
}

function Test-Writable([string]$Path) {
    # Opened for writing without changing it: a read-only file, or one another process holds, is not writable.
    if ((Get-Item -LiteralPath $Path -Force).IsReadOnly) { return $false }
    try { $s = [IO.File]::Open($Path, 'Open', 'ReadWrite', 'ReadWrite'); $s.Dispose(); $true }
    catch { $false }
}

# The file's text split into lines, each with the character offsets of its start and of its end (the end
# before its line ending) and of the next line's start.
function Get-Lines([string]$Text) {
    $lines = New-Object System.Collections.Generic.List[object]
    $start = 0
    while ($start -lt $Text.Length) {
        $nl = $Text.IndexOf("`n", $start)
        $next = if ($nl -lt 0) { $Text.Length } else { $nl + 1 }
        $stop = if ($nl -lt 0) { $Text.Length } else { $nl }
        if ($stop -gt $start -and $Text[$stop - 1] -eq "`r") { $stop-- }
        $lines.Add([pscustomobject]@{ Text = $Text.Substring($start, $stop - $start); Start = $start; Next = $next })
        $start = $next
    }
    , $lines
}

function Get-ImportTarget($Lines) {
    $fence = $null
    foreach ($l in $Lines) {
        $t = $l.Text.Trim()
        if ($fence) { if ($t.StartsWith($fence)) { $fence = $null }; continue }
        if ($t -match '^(```|~~~)') { $fence = $Matches[1]; continue }
        foreach ($f in $Files) {
            if ($t -eq "@$f" -or $t -eq "@./$f") { return $f }
        }
    }
    $null
}

function Get-Diff([string[]]$Old, [string[]]$New, [string]$File, [string]$Release) {
    # A unified difference of the lines between the markers, from their longest common subsequence.
    $n = $Old.Count; $m = $New.Count
    $w = $m + 1
    $lcs = New-Object 'int[]' (($n + 1) * $w)   # lcs[i * w + j]: the common length of Old[i..] and New[j..]
    for ($i = $n - 1; $i -ge 0; $i--) {
        for ($j = $m - 1; $j -ge 0; $j--) {
            if ($Old[$i] -ceq $New[$j]) { $lcs[$i * $w + $j] = $lcs[($i + 1) * $w + $j + 1] + 1 }
            else {
                $down = $lcs[($i + 1) * $w + $j]; $right = $lcs[$i * $w + $j + 1]
                $lcs[$i * $w + $j] = if ($down -gt $right) { $down } else { $right }
            }
        }
    }
    $out = New-Object System.Collections.Generic.List[string]
    $out.Add("--- $File (now)"); $out.Add("+++ $File (Deskcheck $Release)"); $out.Add("@@ -1,$n +1,$m @@")
    $i = 0; $j = 0
    while ($i -lt $n -or $j -lt $m) {
        if ($i -lt $n -and $j -lt $m -and $Old[$i] -ceq $New[$j]) { $out.Add(' ' + $Old[$i]); $i++; $j++ }
        elseif ($j -lt $m -and ($i -ge $n -or $lcs[$i * $w + $j + 1] -ge $lcs[($i + 1) * $w + $j])) { $out.Add('+' + $New[$j]); $j++ }
        else { $out.Add('-' + $Old[$i]); $i++ }
    }
    ($out -join "`n") + "`n"
}

# True when git, run in the project root, says the file is ignored (.gitignore, a global ignore file or the
# repository's exclude file). Outside a git repository, with git missing or on any failure: false, never an error.
function Test-GitIgnored([string]$Root, [string]$File) {
    # Both streams read asynchronously (Invoke-NativeCapture), so the 20 s limit holds even while git keeps its output
    # open; a git that does not answer in time, or cannot start, counts as not ignored.
    try {
        $r = Invoke-NativeCapture 'git' @('check-ignore', '-q', '--', $File) $Root 20000
        return ((-not $r.timed_out) -and $r.exit -eq 0)
    }
    catch { return $false }
}

function New-Entry([string]$File, [string]$Hash, [string]$Action, [bool]$Bom, [string]$Eol, [bool]$AddsNewline, $Section, $Diff, $Content) {
    # Content is the file's new bytes (as Latin-1 text), or $null when nothing is written; it is not printed.
    [pscustomobject]@{
        Out     = [ordered]@{ file = $File; hash = $Hash; action = $Action; bom = $Bom; eol = $Eol; adds_final_newline = $AddsNewline; section = $Section; diff = $Diff; ignored = (Test-GitIgnored $ProjectRoot $File) }
        Content = $Content
    }
}

function Get-FilePlan([string]$Root, [string]$File, [string]$Section, [string]$Release) {
    $path = Join-Path $Root $File
    $bytes = [IO.File]::ReadAllBytes($path)
    $hash = Get-Hash $bytes
    if ([Array]::IndexOf($bytes, [byte]0) -ge 0 -or ($bytes.Length -ge 2 -and (($bytes[0] -eq 0xFF -and $bytes[1] -eq 0xFE) -or ($bytes[0] -eq 0xFE -and $bytes[1] -eq 0xFF)))) {
        return [pscustomobject]@{ Refusal = [ordered]@{ file = $File; code = 'setup.file_not_utf8'
                message = "$File is in UTF-16 or holds a NUL byte; save it as UTF-8, then run the setup again"; would_add = $Section }
        }
    }
    $bom = $bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF
    $text = $Latin1.GetString($bytes)
    # The lines are read after the byte-order mark; $mark puts it back in front of a spliced file.
    $mark = if ($bom) { $text.Substring(0, 3) } else { '' }
    $body = $text.Substring($mark.Length)
    $nl = $text.IndexOf("`n")
    $eol = if ($nl -gt 0 -and $text[$nl - 1] -eq "`r") { "`r`n" } elseif ($nl -ge 0) { "`n" } else { "`r`n" }
    $eolName = if ($eol -eq "`n") { 'lf' } else { 'crlf' }
    $sectionHere = $Section.Replace("`n", $eol)
    $lines = Get-Lines $body
    $begins = @(for ($k = 0; $k -lt $lines.Count; $k++) { if ($lines[$k].Text.Trim() -eq $Begin) { $k } })
    $ends = @(for ($k = 0; $k -lt $lines.Count; $k++) { if ($lines[$k].Text.Trim() -eq $End) { $k } })
    if ($begins.Count -gt 1 -or ($begins.Count -eq 1 -and -not @($ends | Where-Object { $_ -gt $begins[0] }))) {
        return [pscustomobject]@{ Refusal = [ordered]@{ file = $File; code = 'setup.malformed_section'
                    message = "$File holds $(if ($begins.Count -gt 1) { 'two or more begin markers' } else { 'a begin marker without an end marker' }); fix the section by hand, then run the setup again"
                    would_add = $Section }
        }
    }
    if ($begins.Count -eq 0) {
        $adds = $body.Length -gt 0 -and -not $body.EndsWith("`n")
        $content = $text + $(if ($adds) { $eol } else { '' }) + $sectionHere + $eol
        $add = New-Entry $File $hash 'add' $bom $eolName $adds $sectionHere $null $content
        $target = Get-ImportTarget $lines
        # An import is kept only when it reaches a section (Get-Plan); the add plan is its fallback.
        if ($target) { return [pscustomobject]@{ Entry = (New-Entry $File $hash 'import-skip' $bom $eolName $false $null $null $null); Import = $target; Fallback = $add } }
        return [pscustomobject]@{ Entry = $add }
    }
    $b = $begins[0]
    $e = @($ends | Where-Object { $_ -gt $b })[0]
    $old = @($lines[$b..$e] | ForEach-Object { $_.Text })
    $new = @($Section -split "`n")
    if (($old -join "`n") -ceq ($new -join "`n")) {
        return [pscustomobject]@{ Entry = (New-Entry $File $hash 'none' $bom $eolName $false $null $null $null) }
    }
    # Only the lines between the markers change: from the begin line's start to the end line's text end.
    $endLine = $lines[$e]
    $stop = $endLine.Start + $endLine.Text.Length
    $content = $mark + $body.Substring(0, $lines[$b].Start) + $sectionHere + $body.Substring($stop)
    $oldShown = @($old | ForEach-Object { $Utf8.GetString($Latin1.GetBytes($_)) })
    [pscustomobject]@{ Entry = (New-Entry $File $hash 'replace' $bom $eolName $false $sectionHere (Get-Diff $oldShown $new $File $Release) $content) }
}

function Test-ReachesSection([string]$File, $Entries, $Imports) {
    # Following $File's imports reaches a planned file that imports nothing: one that has or gets the section.
    $seen = @{ $File = $true }
    $at = $Imports[$File]
    while ($true) {
        if (-not $Entries.Contains($at)) { return $false }
        if (-not $Imports.ContainsKey($at)) { return $true }
        if ($seen.ContainsKey($at)) { return $false }
        $seen[$at] = $true
        $at = $Imports[$at]
    }
}

function Get-Plan([string]$Root, [string]$Release) {
    $section = Get-Section $Release
    $entries = [ordered]@{}
    $imports = @{}
    $fallbacks = @{}
    $refusals = New-Object System.Collections.Generic.List[object]
    foreach ($f in $Files) {
        $path = Join-Path $Root $f
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            if ($Optional -contains $f) { continue }
            $content = $section.Replace("`n", "`r`n") + "`r`n"
            $created = New-Entry $f 'absent' 'create' $false 'crlf' $false $content $null $content
            if ($f -eq 'AGENTS.md') { $entries[$f] = $created }
            else {
                $content = "@AGENTS.md`r`n"
                $entries[$f] = New-Entry $f 'absent' 'create-import' $false 'crlf' $false $content $null $content
                $imports[$f] = 'AGENTS.md'
                $fallbacks[$f] = $created
            }
            continue
        }
        $p = Get-FilePlan $Root $f $section $Release
        if ($p.PSObject.Properties['Refusal']) { $refusals.Add($p.Refusal); continue }
        $entries[$f] = $p.Entry
        if ($p.PSObject.Properties['Import']) { $imports[$f] = $p.Import; $fallbacks[$f] = $p.Fallback }
    }
    # An import that reaches no section is none: the first such file, in the order of $Files, takes its add plan,
    # and the rest are checked again (a loop of imports is broken at its first file).
    do {
        $broken = @($Files | Where-Object { $imports.ContainsKey($_) -and -not (Test-ReachesSection $_ $entries $imports) })
        if ($broken.Count -gt 0) {
            $entries[$broken[0]] = $fallbacks[$broken[0]]
            $imports.Remove($broken[0])
        }
    } while ($broken.Count -gt 0)
    # Only a file the plan writes must be writable.
    foreach ($f in @($entries.Keys)) {
        $e = $entries[$f]
        if ($e.Content -eq $null -or $e.Out.hash -eq 'absent') { continue }
        if (-not (Test-Writable (Join-Path $Root $f))) {
            $refusals.Add([ordered]@{ file = $f; code = 'setup.file_not_writable'
                    message = "$f cannot be written (read-only, or open in another program)"; would_add = $section })
            $entries.Remove($f)
        }
    }
    # An OrderedDictionary's Values cannot go into @() on Windows PowerShell 5.1 ("Argument types do not match").
    $list = @(foreach ($k in $entries.Keys) { $entries[$k] })
    $writes = @($list | Where-Object { $_.Content -ne $null })
    $status = if ($refusals.Count -gt 0) { 'refused' } elseif ($writes.Count -eq 0) { 'set-up' } else { 'plan' }
    [pscustomobject]@{ Release = $Release; Status = $status; Entries = $list; Refusals = $refusals.ToArray() }
}

function ConvertTo-PlanJson($Plan) {
    $doc = [ordered]@{
        schema   = 'deskcheck.pointer-plan/1'
        release  = $Plan.Release
        status   = $Plan.Status
        files    = @($Plan.Entries | ForEach-Object { $_.Out })
        refusals = @($Plan.Refusals)
    }
    ConvertTo-AsciiJson (ConvertTo-Json -InputObject $doc -Depth 6)
}

# --- usage --------------------------------------------------------------------------------------------------
if ($args.Count -gt 0) { Exit-Usage "unknown parameter or argument: $($args -join ' ')" }
$modes = @('Console', 'Show', 'Write')
$Mode = @($modes | Where-Object { $_ -eq $Mode })[0]
if (-not $Mode) { Exit-Usage "unknown mode; the modes are $($modes -join ', ')" }
$Expect = @($Expect | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($Mode -eq 'Write' -and $Expect.Count -eq 0) { Exit-Usage 'Write needs -Expect: the hashes Show printed' }
if (-not $ProjectRoot) { $ProjectRoot = (Get-Location).ProviderPath }
if (-not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) { Exit-Usage "-ProjectRoot is not a folder: $ProjectRoot" }
$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).ProviderPath

$release = Get-Release
$plan = Get-Plan $ProjectRoot $release

if ($Mode -eq 'Show') {
    [Console]::Out.Write((ConvertTo-PlanJson $plan) + "`n")
    exit 0
}

function Exit-Refused($Plan) {
    $first = $Plan.Refusals[0]
    Write-Envelope $first.code $first.message ([ordered]@{ file = $first.file; would_add = $first.would_add })
    exit 1
}

function Write-WriteJson([string]$Status, $Files) {
    $doc = [ordered]@{ schema = 'deskcheck.pointer-write/1'; status = $Status; files = @($Files) }
    [Console]::Out.Write((ConvertTo-AsciiJson (ConvertTo-Json -InputObject $doc -Depth 4)) + "`n")
}

function Exit-SetUp($Plan) {
    $text = "This project is already set up for Deskcheck $($Plan.Release).`n"
    if ($Mode -eq 'Write') {
        [Console]::Error.Write($text)
        Write-WriteJson 'set-up' @()
    }
    else { [Console]::Out.Write($text) }
    exit 0
}

# Every planned file is written whole, after the last check; one that cannot be written stops the rest.
function Write-Plan($Plan) {
    $files = @()
    foreach ($e in @($Plan.Entries | Where-Object { $_.Content -ne $null })) {
        $path = Join-Path $ProjectRoot $e.Out.file
        [IO.File]::WriteAllBytes($path, $Latin1.GetBytes($e.Content))
        $note = if ($e.Out.adds_final_newline) { ' (added a line break before the section)' } else { '' }
        $line = "wrote $($e.Out.file)$note`n"
        if ($Mode -eq 'Write') { [Console]::Error.Write($line) } else { [Console]::Out.Write($line) }
        $files += [ordered]@{ file = $e.Out.file; added_line_break = [bool]$e.Out.adds_final_newline }
    }
    if ($Mode -eq 'Write') { Write-WriteJson 'written' $files }
    exit 0
}

if ($plan.Status -eq 'refused') {
    if ($Mode -eq 'Console') {
        foreach ($r in $plan.Refusals) { [Console]::Out.Write("$($r.file): cannot be written - $($r.message). It would get:`n$($r.would_add)`n`n") }
    }
    Exit-Refused $plan
}
if ($plan.Status -eq 'set-up') { Exit-SetUp $plan }

if ($Mode -eq 'Write') {
    # Each planned file must still be what Show hashed: a file that changed since, or one -Expect does not
    # name, writes nothing at all.
    $expected = @{}
    foreach ($pair in $Expect) {
        $k = $pair.LastIndexOf('=')
        if ($k -gt 0) { $expected[$pair.Substring(0, $k).Replace('\', '/')] = $pair.Substring($k + 1) }
    }
    $changed = @($plan.Entries | Where-Object { $_.Content -ne $null -and $expected[$_.Out.file] -ne $_.Out.hash } | ForEach-Object { $_.Out.file })
    if ($changed.Count -gt 0) {
        Write-Envelope 'setup.file_changed' "changed since Show, or not in -Expect: $($changed -join ', '); run Show again" ([ordered]@{ files = $changed })
        exit 1
    }
    Write-Plan $plan
}

# Console: show the plan, ask once, write on y or yes.
foreach ($e in $plan.Entries) {
    $o = $e.Out
    [Console]::Out.Write("$($o.file): $($o.action)`n")
    if ($o.action -eq 'replace') { [Console]::Out.Write($o.diff + "`n") }
    elseif ($o.section) { [Console]::Out.Write($o.section.TrimEnd("`r", "`n") + "`n`n") }
    if ($o.adds_final_newline) { [Console]::Out.Write("($($o.file) ends without a line break: a line break is added before the section)`n`n") }
}
[Console]::Out.Write('Write these changes? [y/N] ')
$answer = [Console]::In.ReadLine()
[Console]::Out.Write("`n")
if ($answer -and @('y', 'yes') -contains $answer.Trim().ToLowerInvariant()) { Write-Plan $plan }
Write-Envelope 'setup.declined' 'nothing was written: the answer was not y or yes'
exit 1
