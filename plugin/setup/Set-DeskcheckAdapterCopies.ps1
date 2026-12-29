<#
.SYNOPSIS
  The record of a project's adapter copies, and the replacement of the untouched ones.
.DESCRIPTION
  The record is deskcheck.adapter-copies.json in the project's root, beside deskcheck.toml, committed (init git-ignores
  the .deskcheck folder, so it cannot live there): per copied adapter file its path (relative to
  the project, forward slashes, sorted), the release it came from and the SHA-256 of the original. The hash ignores the
  line endings, so a checkout through git's autocrlf is not a change. A record that is not valid JSON or has another
  schema is refused in every mode that reads it, nothing written: setup.adapter_record_invalid, exit 1.

  -Mode Show     One object {"copies": [{"path", "state"}]}. state is untouched (the bytes are those recorded), changed,
                 missing (recorded, the file is gone) or unrecorded (a copy with no record of its original). Without
                 -Source only the recorded copies are named. With -Source (a folder laid out like the project) each file
                 that the source holds and the project has, with no entry in the record, is named too, as unrecorded.
                 An unrecorded copy counts as changed.
  -Mode Record   -Release, -Files (relative paths, a comma-separated list or several): writes the record entry of each of
                 these files from its bytes now. The entries of the other files stay as they are.
                 With -Original (one file, outside the project or in it: the release's own file) the one file of -Files is
                 recorded with the hash of that original: a copy a person merged by hand then stays "changed", and the
                 next update does not replace it.
  -Mode Replace  -Source (a folder laid out like the project: the new release's adapter files at the recorded relative
                 paths), -Release, -BackupDir. An untouched copy is replaced by the source's file, or removed when the
                 source has none. A file the source holds more (in the project there is none) is added when a folder
                 above it, inside the project, directly holds an untouched recorded copy (for a file in the project's top
                 folder: that folder); every other such file is named in "not_added". The new release and hash are
                 recorded. A changed or unrecorded copy keeps every byte and is named in "kept"; a recorded file that is
                 gone is named in "missing" and not made again. The old bytes, and the old record, go to -BackupDir.
                 Prints {"replaced", "added", "not_added", "removed", "kept": [{"path", "state"}], "missing"}.
                 A write that fails half way (a file held open, read-only, disk full) puts back what was written, by the
                 code of Restore, and refuses: setup.adapter_replace_failed, the file in details.path. When putting
                 back fails too, the message says so and names -BackupDir, whose undo.json stays.
  -Mode Restore  -BackupDir: puts the old bytes and the old record back, removes what Replace added. A file that no
                 longer has the bytes Replace wrote was changed since: it keeps every byte and its record entry, and is
                 named in "kept"; a record entry made since for another file stays too. After a Replace that never ended
                 such a file may be one cut short: the old bytes go back, and the bytes found are copied to a folder
                 beside -BackupDir, named in "set_aside". Prints {"restored", "removed", "kept": [{"path", "state"}],
                 "set_aside"}. A file it cannot write: setup.adapter_restore_failed, undo.json and the record stay as
                 they are.

  A path that leaves the project (through "..", an absolute path or a junction), in the arguments or in the record, is
  refused, nothing written: setup.adapter_path_outside_project, exit 1. A junction or link in -Source is refused the
  same way, setup.adapter_source_link: its files would be taken for files the release no longer has.
  Every file is written beside its target first (<file>.deskcheck-part) and renamed over it, so a call that is ended
  leaves the old bytes or the new ones; the next Replace or Restore deletes a part left behind.
  The JSON on stdout is ASCII (non-ASCII characters as \uXXXX), so a console code page cannot damage a path.
#>
param(
    [ValidateSet('Show', 'Record', 'Replace', 'Restore')]
    [string]$Mode = 'Show',
    [string]$Project = '',
    [string]$Source = '',
    [string]$Release = '',
    [string[]]$Files = @(),
    [string]$Original = '',
    [string]$BackupDir = ''
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

$RecordSchema = 'deskcheck.adapter-copies/1'
$UndoSchema = 'deskcheck.adapter-copies-undo/1'
$RecordName = 'deskcheck.adapter-copies.json'

if (-not $Project -or -not (Test-Path -LiteralPath $Project -PathType Container)) { Exit-Usage '-Project must name an existing folder' }
$root = [IO.Path]::GetFullPath($Project).TrimEnd('\', '/')
$recordPath = Join-Path $root 'deskcheck.adapter-copies.json'
# The full paths this run opened for writing or deleted: only these need putting back after a failure.
$script:Touched = @{}
$script:AsideDir = $null

# True while the record is read by Restore: one that cannot be used is then an exception, not the end of the script.
$script:RecordThrows = $false

function Exit-Outside([string]$Path) {
    if ($script:RecordThrows) { throw "the path leaves the project: $Path" }
    Exit-Refused 'setup.adapter_path_outside_project' "the path leaves the project: $Path" ([ordered]@{ path = $Path })
}

# The path as the record writes it (forward slashes, no "." parts), or a refusal when it leaves the project: empty,
# rooted, with a drive or stream colon, with "..", or through a folder or file that is a junction or a link.
function ConvertTo-RelativePath([string]$Path) {
    $slashed = $Path.Trim().Replace('\', '/')
    if (-not $slashed -or $slashed.StartsWith('/') -or $slashed -match ':') { Exit-Outside $Path }
    $parts = @($slashed.Split('/') | Where-Object { $_ -and $_ -ne '.' })
    if ($parts.Count -eq 0 -or $parts -contains '..') { Exit-Outside $Path }
    $walk = $root
    foreach ($part in $parts) {
        $walk = Join-Path $walk $part
        if ((Test-Path -LiteralPath $walk) -and (Test-LinkItem (Get-Item -LiteralPath $walk -Force))) { Exit-Outside $Path }
    }
    $parts -join '/'
}

function Get-FullPath([string]$Relative) { Join-Path $root ($Relative.Replace('/', '\')) }

# The SHA-256 of a file with CRLF read as LF.
function Get-CopyHash([string]$FullPath) {
    $latin = [Text.Encoding]::GetEncoding(28591)
    $bytes = $latin.GetBytes($latin.GetString([IO.File]::ReadAllBytes($FullPath)).Replace("`r`n", "`n"))
    $sha = [Security.Cryptography.SHA256]::Create()
    try { -join ($sha.ComputeHash($bytes) | ForEach-Object { $_.ToString('x2') }) } finally { $sha.Dispose() }
}

function Sort-Ordinal([string[]]$Items) {
    $list = New-Object 'System.Collections.Generic.List[string]'
    foreach ($i in $Items) { $list.Add($i) }
    $list.Sort([StringComparer]::Ordinal)
    , @($list)
}

# The files under a folder, as paths relative to it. A junction or a link in it is refused: its files would not be seen.
function Get-FolderFiles([string]$Folder) {
    $found = New-Object 'System.Collections.Generic.List[string]'
    $stack = New-Object 'System.Collections.Generic.Stack[string]'
    $stack.Push($Folder)
    $base = $Folder.TrimEnd('\') + '\'
    while ($stack.Count -gt 0) {
        foreach ($item in @(Get-ChildItem -LiteralPath $stack.Pop() -Force)) {
            $relative = $item.FullName.Substring($base.Length).Replace('\', '/')
            if (Test-LinkItem $item) {
                Exit-Refused 'setup.adapter_source_link' "the source holds a junction or a link: $relative" ([ordered]@{ path = $relative })
            }
            if ($item.PSIsContainer) { $stack.Push($item.FullName) } else { $found.Add($relative) }
        }
    }
    , @($found)
}

function Exit-Invalid([string]$Why) {
    if ($script:RecordThrows) { throw $Why }
    Exit-Refused 'setup.adapter_record_invalid' "the record $RecordName cannot be used: $Why" ([ordered]@{ path = $RecordName })
}

# The record as a table path -> {release, sha256}; every path checked. An absent record is an empty table. A record that
# is no JSON, has another schema or an entry of another shape is refused.
function Read-Record([string]$Path = $recordPath) {
    $table = @{}
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $table }
    try { $text = [IO.File]::ReadAllText($Path) } catch { Exit-Invalid 'it cannot be read' }
    try { $doc = $text | ConvertFrom-Json } catch { Exit-Invalid 'it is not valid JSON' }
    if ($null -eq $doc -or $doc -isnot [pscustomobject]) { Exit-Invalid 'it is not a JSON object' }
    if ($doc.schema -ne $RecordSchema) { Exit-Invalid "its schema is not $RecordSchema" }
    if ($doc.files -isnot [array]) { Exit-Invalid '"files" is not a list' }
    foreach ($entry in $doc.files) {
        if ($entry -isnot [pscustomobject] -or $entry.path -isnot [string] -or -not $entry.path -or $entry.release -isnot [string] -or
            $entry.sha256 -isnot [string] -or $entry.sha256 -notmatch '^[0-9a-f]{64}$') { Exit-Invalid 'an entry has no path, release or SHA-256 of the right kind' }
        $path = ConvertTo-RelativePath $entry.path
        if ($table.ContainsKey($path)) { Exit-Invalid "the path $path is listed twice" }
        $table[$path] = [pscustomobject]@{ release = $entry.release; sha256 = $entry.sha256 }
    }
    $table
}

# The one way this script writes a file, so that the file holds its old bytes or the new ones whenever the process ends:
# Restore takes any other bytes for a person's. The path counts as touched once the new bytes are there.
function Write-FileBytes([string]$To, [byte[]]$Bytes) {
    $dir = Split-Path -Parent $To
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    Write-WholeFile $To $Bytes
    $script:Touched[$To] = $true
}

function Write-Record($Table) {
    $entries = @(foreach ($path in (Sort-Ordinal @($Table.Keys))) {
            [ordered]@{ path = $path; release = $Table[$path].release; sha256 = $Table[$path].sha256 }
        })
    $json = ConvertTo-Json -Depth 4 -InputObject ([ordered]@{ schema = $RecordSchema; files = $entries })
    Write-FileBytes $recordPath ((New-Object Text.UTF8Encoding($false)).GetBytes($json.Replace("`r`n", "`n") + "`n"))
}

# 'untouched', 'changed' or 'missing' for a recorded path.
function Get-CopyState([string]$Relative, $Entry) {
    $full = Get-FullPath $Relative
    if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { return 'missing' }
    if ((Get-CopyHash $full) -eq $Entry.sha256) { 'untouched' } else { 'changed' }
}

function Write-Result($Object) { [Console]::Out.WriteLine((ConvertTo-AsciiJson (ConvertTo-Json -Compress -Depth 5 -InputObject $Object))) }

function Copy-Bytes([string]$From, [string]$To) { Write-FileBytes $To ([IO.File]::ReadAllBytes($From)) }

# Removes the empty folders above a deleted file, up to the project.
function Remove-EmptyParents([string]$FullPath) {
    $dir = Split-Path -Parent $FullPath
    while ($dir.Length -gt $root.Length -and $dir.StartsWith($root + '\') -and
        (Test-Path -LiteralPath $dir) -and @(Get-ChildItem -LiteralPath $dir -Force).Count -eq 0) {
        Remove-Item -LiteralPath $dir -Force
        $dir = Split-Path -Parent $dir
    }
}

# The files of -Source as relative paths; its folders must not hold a junction or a link.
function Get-SourceFiles {
    if (-not $Source -or -not (Test-Path -LiteralPath $Source -PathType Container)) { Exit-Usage '-Source must name an existing folder' }
    Get-FolderFiles ([IO.Path]::GetFullPath($Source))
}

function Get-SortedKeys($Table) { Sort-Ordinal @($Table.Keys) }

# Puts back what a failed Replace of this very call wrote: the files in -Only (a table of full paths), blind, because
# nobody else had them since. Goes on past a file it cannot write; undo.json is removed when all went well.
function Undo-ThisReplace($Undo, $Only) {
    $failed = New-Object System.Collections.Generic.List[object]
    foreach ($path in @($Undo.restore)) {
        $full = Get-FullPath $path
        if (-not $Only.ContainsKey($full)) { continue }
        try { Copy-Bytes (Get-BackupPath $path) $full } catch { $failed.Add([pscustomobject]@{ path = $path; message = $_.Exception.Message }) }
    }
    foreach ($path in @($Undo.added)) {
        $full = Get-FullPath $path
        try {
            if ((Test-Path -LiteralPath $full -PathType Leaf) -and $Only.ContainsKey($full)) { Remove-Item -LiteralPath $full -Force }
            if (-not (Test-Path -LiteralPath $full)) { Remove-EmptyParents $full }
        } catch { $failed.Add([pscustomobject]@{ path = $path; message = $_.Exception.Message }) }
    }
    try { if ($Only.ContainsKey($recordPath)) { Restore-OldRecord $Undo } } catch { $failed.Add([pscustomobject]@{ path = $RecordName; message = $_.Exception.Message }) }
    if ($failed.Count -eq 0) { try { Remove-Undo } catch { $failed.Add([pscustomobject]@{ path = 'undo.json'; message = $_.Exception.Message }) } }
    [pscustomobject]@{ Failed = $failed.ToArray() }
}

function Get-BackupPath([string]$Relative) { Join-Path $BackupDir ('files\' + $Relative.Replace('/', '\')) }

function Remove-Undo { Remove-Item -LiteralPath (Join-Path $BackupDir 'undo.json') -Force }

function Restore-OldRecord($Undo) {
    if ($Undo.had_record) { Copy-Bytes (Join-Path $BackupDir 'record.json') $recordPath }
    elseif (Test-Path -LiteralPath $recordPath) { Remove-Item -LiteralPath $recordPath -Force }
}

# The record at a path as a table, or $null when it cannot be used.
function Read-UsableRecord([string]$Path) {
    $script:RecordThrows = $true
    try { Read-Record $Path } catch { $null } finally { $script:RecordThrows = $false }
}

# Copies the bytes found at a path to a folder beside -BackupDir (the caller deletes -BackupDir) and returns the copy's path.
function Copy-Aside([string]$Relative) {
    if (-not $script:AsideDir) { $script:AsideDir = $BackupDir.TrimEnd('\', '/') + '-set-aside-' + [DateTime]::UtcNow.ToString('yyyyMMddHHmmss') }
    $to = Join-Path $script:AsideDir ($Relative.Replace('/', '\'))
    Copy-Bytes (Get-FullPath $Relative) $to
    $to
}

# Restore: the way back of an earlier Replace. A person may have changed the files since, so each one is compared first.
function Invoke-Undo($Undo) {
    $written = @{}
    foreach ($w in @($Undo.written)) { $written[(ConvertTo-RelativePath ([string]$w.path))] = [string]$w.sha256 }
    # Replace writes this file last: without it the call ended half way, and a file with other bytes may be one cut short.
    $ended = Test-Path -LiteralPath (Join-Path $BackupDir 'ended') -PathType Leaf
    foreach ($path in @($Undo.restore) + @($Undo.added)) { if ($path) { Remove-PartFile (Get-FullPath (ConvertTo-RelativePath ([string]$path))) } }
    Remove-PartFile $recordPath
    $restored = @(); $removed = @(); $kept = @(); $aside = @()
    $failed = New-Object System.Collections.Generic.List[object]
    foreach ($path in @(@($Undo.restore) | ForEach-Object { ConvertTo-RelativePath ([string]$_) })) {
        $full = Get-FullPath $path
        $old = Get-BackupPath $path
        try {
            if (Test-Path -LiteralPath $full -PathType Leaf) {
                $now = Get-CopyHash $full
                if ($now -eq (Get-CopyHash $old)) { $restored += $path; continue }
                if (-not $written.ContainsKey($path) -or $now -ne $written[$path]) {
                    if ($ended) { $kept += $path; continue }
                    if ((Get-Item -LiteralPath $full -Force).Length -gt 0) { $aside += (Copy-Aside $path) }
                }
            }
            Copy-Bytes $old $full
            $restored += $path
        } catch { $failed.Add([pscustomobject]@{ path = $path; message = $_.Exception.Message }) }
    }
    foreach ($path in @(@($Undo.added) | ForEach-Object { ConvertTo-RelativePath ([string]$_) })) {
        $full = Get-FullPath $path
        try {
            if (Test-Path -LiteralPath $full -PathType Leaf) {
                if ((Get-CopyHash $full) -ne $written[$path]) {
                    if ($ended) { $kept += $path; continue }
                    if ((Get-Item -LiteralPath $full -Force).Length -gt 0) { $aside += (Copy-Aside $path) }
                }
                Remove-Item -LiteralPath $full -Force
            }
            if (-not (Test-Path -LiteralPath $full)) { Remove-EmptyParents $full }
            $removed += $path
        } catch { $failed.Add([pscustomobject]@{ path = $path; message = $_.Exception.Message }) }
    }
    # The record comes last and only when every file is settled: a Restore run again still finds what Replace recorded.
    if ($failed.Count -eq 0) {
        try {
            $now = Read-UsableRecord $recordPath
            if ($null -eq $now -or -not (Test-Path -LiteralPath $recordPath -PathType Leaf)) {
                # No record, or one nobody can read (a merge left half done, say): the old one goes back, those bytes are kept aside.
                if ($ended -and (Test-Path -LiteralPath $recordPath -PathType Leaf)) { $aside += (Copy-Aside $RecordName) }
                Restore-OldRecord $Undo
            } else {
                $table = @{}
                if ($Undo.had_record) { $table = Read-Record (Join-Path $BackupDir 'record.json') }
                # What Replace did not touch is as the record says now; a kept file keeps its entry of now.
                $settled = @{}
                foreach ($path in @($restored) + @($removed)) { $settled[$path] = $true }
                $same = $true
                foreach ($path in @(@($table.Keys) + @($now.Keys) | Select-Object -Unique)) {
                    if ($settled.ContainsKey($path)) { continue }
                    $was = $table[$path]; $is = $now[$path]
                    if ($was -and $is -and $was.release -eq $is.release -and $was.sha256 -eq $is.sha256) { continue }
                    $same = $false
                    if ($is) { $table[$path] = $is } else { $table.Remove($path) }
                }
                if ($same) { Restore-OldRecord $Undo } else { Write-Record $table }
            }
        } catch { $failed.Add([pscustomobject]@{ path = $RecordName; message = $_.Exception.Message }) }
    }
    if ($failed.Count -eq 0) { try { Remove-Undo } catch { $failed.Add([pscustomobject]@{ path = 'undo.json'; message = $_.Exception.Message }) } }
    [pscustomobject]@{ Restored = $restored; Removed = $removed; Kept = $kept; Aside = $aside; Failed = $failed.ToArray() }
}

switch ($Mode) {
    'Record' {
        if (-not $Release) { Exit-Usage '-Release is required' }
        $named = @($Files | ForEach-Object { $_ -split ',' } | Where-Object { $_.Trim() })
        if ($Original) {
            if ($named.Count -ne 1) { Exit-Usage '-Original is the original of one file: name exactly one in -Files' }
            if (-not (Test-Path -LiteralPath $Original -PathType Leaf)) { Exit-Usage '-Original must name an existing file' }
        }
        $table = Read-Record
        $recorded = @()
        foreach ($raw in $named) {
            $path = ConvertTo-RelativePath $raw
            $full = Get-FullPath $path
            if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { Exit-Refused 'setup.adapter_file_missing' "no such file in the project: $path" ([ordered]@{ path = $path }) }
            $table[$path] = [pscustomobject]@{ release = $Release; sha256 = (Get-CopyHash $(if ($Original) { [IO.Path]::GetFullPath($Original) } else { $full })) }
            $recorded += $path
        }
        Write-Record $table
        Write-Result ([ordered]@{ recorded = (Sort-Ordinal @($recorded | Select-Object -Unique)) })
    }
    'Show' {
        $table = Read-Record
        $copies = @{}
        foreach ($path in $table.Keys) { $copies[$path] = Get-CopyState $path $table[$path] }
        # With -Source: a file the source holds, the project has and the record does not list.
        if ($Source) {
            foreach ($f in (Get-SourceFiles)) {
                $path = ConvertTo-RelativePath $f
                if (-not $copies.ContainsKey($path) -and (Test-Path -LiteralPath (Get-FullPath $path) -PathType Leaf)) { $copies[$path] = 'unrecorded' }
            }
        }
        Write-Result ([ordered]@{ copies = @(foreach ($path in (Get-SortedKeys $copies)) { [ordered]@{ path = $path; state = $copies[$path] } }) })
    }
    'Replace' {
        if (-not $Release) { Exit-Usage '-Release is required' }
        if (-not $BackupDir) { Exit-Usage '-BackupDir is required' }
        $undoPath = Join-Path $BackupDir 'undo.json'
        if (Test-Path -LiteralPath $undoPath) { Exit-Refused 'setup.backup_exists' "an earlier replace is still in $BackupDir" ([ordered]@{ path = $BackupDir }) }
        $sourceFiles = Get-SourceFiles
        $sourceSet = @{}
        foreach ($f in $sourceFiles) { $sourceSet[(ConvertTo-RelativePath $f)] = $true }
        $table = Read-Record
        $hadRecord = Test-Path -LiteralPath $recordPath -PathType Leaf

        # Decide first, write after: a refusal above leaves the project as it was.
        $replaced = @(); $removed = @(); $added = @(); $notAdded = @(); $missing = @(); $kept = @()
        $untouchedDirs = @{}
        foreach ($path in (Get-SortedKeys $table)) {
            $state = Get-CopyState $path $table[$path]
            if ($state -eq 'missing') { $missing += $path; continue }
            if ($state -eq 'changed') { $kept += [ordered]@{ path = $path; state = 'changed' }; continue }
            $untouchedDirs[$(if ($path.Contains('/')) { $path.Substring(0, $path.LastIndexOf('/')) } else { '' })] = $true
            if ($sourceSet.ContainsKey($path)) { $replaced += $path } else { $removed += $path }
        }
        foreach ($path in (Get-SortedKeys $sourceSet)) {
            if ($table.ContainsKey($path)) { continue }
            if (Test-Path -LiteralPath (Get-FullPath $path) -PathType Leaf) { $kept += [ordered]@{ path = $path; state = 'unrecorded' }; continue }
            $parts = @($path -split '/')
            $near = $false
            if ($parts.Count -eq 1) { $near = $untouchedDirs.ContainsKey('') }
            else { for ($n = $parts.Count - 1; $n -ge 1; $n--) { if ($untouchedDirs.ContainsKey(($parts[0..($n - 1)] -join '/'))) { $near = $true; break } } }
            if ($near) { $added += $path } else { $notAdded += $path }
        }

        $undo = $null
        $current = $RecordName
        try {
            New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
            foreach ($path in @($table.Keys) + @($sourceSet.Keys)) { Remove-PartFile (Get-FullPath $path) }
            Remove-PartFile $recordPath
            foreach ($path in @($replaced) + @($removed)) { $current = $path; Copy-Bytes (Get-FullPath $path) (Get-BackupPath $path) }
            if ($hadRecord) { $current = $RecordName; Copy-Bytes $recordPath (Join-Path $BackupDir 'record.json') }
            $script:Touched = @{}
            $current = 'undo.json'
            $sourceRoot = [IO.Path]::GetFullPath($Source)
            # What each file written has after this call: Restore tells by it a copy that was changed since.
            $written = @(foreach ($path in @($replaced) + @($added)) { [ordered]@{ path = $path; sha256 = (Get-CopyHash (Join-Path $sourceRoot ($path.Replace('/', '\')))) } })
            $undo = [ordered]@{ schema = $UndoSchema; had_record = $hadRecord; restore = @(@($replaced) + @($removed)); added = @($added); written = $written }
            Write-FileBytes $undoPath ((New-Object Text.UTF8Encoding($false)).GetBytes((ConvertTo-Json -Depth 4 -InputObject $undo)))
            $undo = [pscustomobject]$undo

            foreach ($path in @($replaced) + @($added)) {
                $current = $path
                $from = Join-Path $sourceRoot ($path.Replace('/', '\'))
                Copy-Bytes $from (Get-FullPath $path)
                $table[$path] = [pscustomobject]@{ release = $Release; sha256 = (Get-CopyHash $from) }
            }
            foreach ($path in $removed) {
                $current = $path
                Remove-Item -LiteralPath (Get-FullPath $path) -Force
                $script:Touched[(Get-FullPath $path)] = $true
                Remove-EmptyParents (Get-FullPath $path)
                $table.Remove($path)
            }
            $current = $RecordName
            Write-Record $table
            # Its absence only makes a later Restore more careful with a changed file, so a failure here is none of Replace.
            try { Write-FileBytes (Join-Path $BackupDir 'ended') $null } catch { }
        } catch {
            $why = $_.Exception.Message
            $back = $null
            if ($null -ne $undo -and $undo -is [pscustomobject]) { $back = Undo-ThisReplace $undo $script:Touched }
            $details = [ordered]@{ path = $current; restored = ($null -eq $back -or $back.Failed.Count -eq 0) }
            if ($details.restored) { Exit-Refused 'setup.adapter_replace_failed' "could not write ${current}: $why Every file is as it was." $details }
            $details.backup = $BackupDir
            Exit-Refused 'setup.adapter_replace_failed' "could not write ${current}: $why Putting back failed too ($($back.Failed[0].path): $($back.Failed[0].message)) The old bytes are in ${BackupDir}, with undo.json. Run Restore there." $details
        }
        Write-Result ([ordered]@{ replaced = @($replaced); added = @($added); not_added = @($notAdded); removed = @($removed); kept = @($kept); missing = @($missing) })
    }
    'Restore' {
        if (-not $BackupDir) { Exit-Usage '-BackupDir is required' }
        $undoPath = Join-Path $BackupDir 'undo.json'
        if (-not (Test-Path -LiteralPath $undoPath -PathType Leaf)) { Exit-Refused 'setup.backup_missing' "no earlier replace in $BackupDir" ([ordered]@{ path = $BackupDir }) }
        $undo = [IO.File]::ReadAllText($undoPath) | ConvertFrom-Json
        $done = Invoke-Undo $undo
        if ($done.Failed.Count -gt 0) {
            Exit-Refused 'setup.adapter_restore_failed' "could not put back $($done.Failed[0].path): $($done.Failed[0].message) The undo.json stays in ${BackupDir}. Run Restore again." ([ordered]@{ path = $done.Failed[0].path; backup = $BackupDir })
        }
        Write-Result ([ordered]@{ restored = @($done.Restored); removed = @($done.Removed); kept = @($done.Kept | ForEach-Object { [ordered]@{ path = $_; state = 'changed' } }); set_aside = @($done.Aside) })
    }
}
