<#
.SYNOPSIS
  Fetches the Windows Server evaluation VHD the golden image is built from (golden step 3), or says what it would
  fetch. Exit 0 done or nothing to do; 1 refused; 2 usage.

.DESCRIPTION
  The VHD is the Windows Server 2022 Datacenter evaluation (build 20348), en-US, from the Microsoft Evaluation Center:
  Microsoft's link https://go.microsoft.com/fwlink/p/?linkid=2195166&clcid=0x409&culture=en-us&country=us, which
  redirected on 2026-11-29 to software-download.microsoft.com/download/pr/20348.169.amd64fre.fe_release_svc_refresh.
  210806-2348_server_serverdatacentereval_en-us.vhd, Content-Length 10208214528 bytes. Microsoft publishes no hash
  for it: the SHA-256 pinned here, 588355586A3B99F1D47CEE02F4861680A7E1BCB353582FBE7DA11E2988E7562F, was measured
  on 2026-12-19 from a download of that link (Get-FileHash of the 10208214528-byte file), and the file is checked by
  its byte count and that hash. The evaluation is for evaluation and testing; its terms are the developer's to read
  and accept (the skill says so before a Write).

  -Mode Show downloads nothing; -Mode Write downloads into -Destination (default %LOCALAPPDATA%\Deskcheck\downloads)
  as <file>.part, checks the size and the SHA-256 and renames it. A file of the right size and the right SHA-256
  already there is not fetched again; with no -Destination, neither is a *.vhd of the right size and SHA-256 in the
  user's Downloads folder (the Downloads known folder of User Shell Folders, else %USERPROFILE%\Downloads; a browser's
  download of it, under any file name; the first by name): path is then that file. A *.vhd in Downloads of the right
  size and other bytes is not present: it is passed over, and so is one that cannot be read (stderr names it). A file at the destination of the right size and other bytes
  is refused (setup.vhd_hash_mismatch) and kept, by Show and by Write: it may be the developer's own, and 10 GB are not
  deleted unasked; delete it to download afresh, or name another -Destination. A file at the destination of another
  size is not the VHD: Show says download, and Write replaces it once a download has passed both checks (a refused
  download leaves it as it was).
  Show hashes a file it would call present too, so "present" always means the right bytes. That reads the whole file,
  and each file of the right size in Downloads the same way: the real 10 GB file took 19 minutes on 2026-12-19 on a
  disk that other builds kept busy (an idle disk is faster; not measured), so run Show in the background. stderr says
  which file is being read. A file of another size is not read.
  Before it downloads, Write removes a <file>.part an earlier run left (killed mid-download) and checks that the
  destination drive has the VHD's size free plus a margin (1 GB, or the size itself when that is smaller).

  Prints one JSON object (schema deskcheck.server-vhd/1):
    {"schema", "status": "download"|"present"|"downloaded", "windows", "url", "size_bytes", "sha256", "path"}
  sha256 is the pinned SHA-256 (upper case hex) in every status: what the file at path has when the status is present
  or downloaded, and what a download must have when it is download. path is the VHD's full path, the -SourceVhd of
  New-DeskcheckGolden.ps1.

  When Microsoft replaces the file behind the link, the download is refused (setup.vhd_size_mismatch, or
  setup.vhd_hash_mismatch when the size is the same) and both pins are out of date. The maintainer downloads the file
  from the link, measures it and changes $size and $sha256 below and the numbers in this help:
    (Get-Item <file>).Length
    (Get-FileHash -Algorithm SHA256 -LiteralPath <file>).Hash

  Refused: setup.download_failed (the download stopped, or a file could not be read for its hash; details.reason; a
  file at the destination, or a finished download's .part, that could not be read is kept: close what holds it open
  and run this again), setup.vhd_size_mismatch (details expected_bytes, got_bytes: Microsoft may have changed the file
  behind the link), setup.vhd_hash_mismatch (details expected_sha256, got_sha256, path, kept: a download of the right
  size has other bytes, and its .part, path, is removed, kept false; or the file that was at the destination before,
  path, has them, and stays, kept true), setup.vhd_no_space (details
  destination, free_bytes, needed_bytes: free space on that drive, or give -Destination on another),
  setup.vhd_no_drive (details destination, drive: -Destination names a drive letter that is not available on this
  machine - no such drive, no media in it, or a locked volume or disconnected share; Show refuses it too),
  setup.vhd_bad_destination, exit 2 (details destination, reason: -Destination is no folder path, such as C:\a:b,
  a name with <>| or a registry path; surrounding quotes and trailing backslashes are dropped first, and ~ and a
  PowerShell drive are resolved),
  setup.download_busy (details path: another Write still downloads into that .part; wait for it or stop it, and it
  is left where it is). None leaves a file of this run, nor a folder it made, but a .part another program holds open
  (stderr names it) and a finished download's .part that could not be read (setup.download_failed names it): the next
  Write removes it first.

  DESKCHECK_SETUP_VHD_URL, DESKCHECK_SETUP_VHD_SIZE, DESKCHECK_SETUP_VHD_SHA256, DESKCHECK_SETUP_VHD_FREE_BYTES,
  DESKCHECK_SETUP_VHD_LOOK_IN and DESKCHECK_SETUP_VHD_SHELL_FOLDERS are the tests' seams: another source (a file:// one),
  its byte count and SHA-256, the destination drive's free bytes, the Downloads folder, and the registry key read for it.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Get-DeskcheckServerVhd.ps1 -Mode Write -Destination D:\vhd
#>
param(
    # Show or Write.
    [string]$Mode = '',
    # The folder the VHD goes into.
    [string]$Destination = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')

if ($Mode -notin @('Show', 'Write')) { Exit-Usage "-Mode is Show or Write: '$Mode'" }
if (-not $Destination) { $Destination = Join-Path $env:LOCALAPPDATA 'Deskcheck\downloads' }
# A shell's "D:\vhd\" arrives under -File as D:\vhd" (the \" is a literal quote): surrounding quotes and trailing
# backslashes go, a bare drive keeps its root.
$dest = $Destination.Trim().Trim('"', "'").TrimEnd('\', '/')
if ($dest -match '^[A-Za-z]:$') { $dest += '\' }

$windows = 'Windows Server 2022 Datacenter evaluation (build 20348), en-US'
$url = 'https://go.microsoft.com/fwlink/p/?linkid=2195166&clcid=0x409&culture=en-us&country=us'
[long]$size = 10208214528
# Measured on 2026-12-19 from a download of the link above; the help says how to measure it again.
[string]$sha256 = '588355586A3B99F1D47CEE02F4861680A7E1BCB353582FBE7DA11E2988E7562F'
if ($env:DESKCHECK_SETUP_VHD_URL) { $url = $env:DESKCHECK_SETUP_VHD_URL }
if ($env:DESKCHECK_SETUP_VHD_SIZE) { $size = [long]$env:DESKCHECK_SETUP_VHD_SIZE }
if ($env:DESKCHECK_SETUP_VHD_SHA256) { $sha256 = $env:DESKCHECK_SETUP_VHD_SHA256.Trim().ToUpperInvariant() }

# [IO.Path]::Combine, not Join-Path: Join-Path ends with a raw DriveNotFoundException on a drive the machine lacks.
# A value GetFullPath cannot take (C:\a:b, <>|) is a usage refusal, not a raw error.
try {
    if (-not $dest) { throw 'it is empty' }
    # ~ and a PowerShell drive mean nothing to .NET: the session resolves them. A drive letter or a UNC path is left to
    # GetFullPath, so a missing drive still reaches setup.vhd_no_drive below.
    if ($dest -notmatch '^([A-Za-z]:|[\\/]{2})') {
        $provider = $null
        $psDrive = $null
        $dest = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($dest, [ref]$provider, [ref]$psDrive)
        if ($provider.Name -ne 'FileSystem') { throw "it is a $($provider.Name) path, not a folder" }
    }
    $path = [IO.Path]::Combine([IO.Path]::GetFullPath($dest), 'WindowsServer2022-eval-en-us.vhd')
}
catch {
    $reason = $_.Exception.Message
    for ($e = $_.Exception; $e; $e = $e.InnerException) { $reason = $e.Message }
    Write-Envelope 'setup.vhd_bad_destination' "-Destination $Destination is not a folder path ($reason): give a folder such as D:\vhd, without a trailing backslash inside quotes" ([ordered]@{ destination = $Destination; reason = $reason })
    exit 2
}
# A drive letter this machine does not have: Show would name a path no Write can fill, and Write's New-Item ended
# with a raw error. A UNC root is left to the download, which names what went wrong.
$root = [IO.Path]::GetPathRoot($path)
if ($root -match '^[A-Za-z]:\\$' -and -not (Test-Path -LiteralPath $root)) {
    Write-Envelope 'setup.vhd_no_drive' "the drive $root of -Destination $Destination is not available on this machine (no such drive, no media, or locked): run this again with -Destination on a drive it has" ([ordered]@{ destination = $Destination; drive = $root })
    exit 1
}
function Write-Answer([string]$Status) {
    $o = [ordered]@{ schema = 'deskcheck.server-vhd/1'; status = $Status; windows = $windows; url = $url; size_bytes = $size; sha256 = $sha256; path = $path }
    ConvertTo-AsciiJson (ConvertTo-Json -Compress -InputObject $o)
}
# The SHA-256 of a file, upper case hex. A 10 GB file takes minutes: stderr says which one is being read.
# A file that cannot be read (held open by a browser still writing it, say) is $null.
function Get-VhdSha256([string]$File) {
    [Console]::Error.WriteLine("reading $File to check its SHA-256 (minutes for a 10 GB file)")
    try { (Get-FileHash -LiteralPath $File -Algorithm SHA256 -ErrorAction Stop).Hash.ToUpperInvariant() }
    catch { $null }
}

if ((Test-Path -LiteralPath $path -PathType Leaf) -and (Get-Item -LiteralPath $path).Length -eq $size) {
    # The right size is not enough: only the right bytes are "present". A wrong file stays where it is.
    $have = Get-VhdSha256 $path
    if ($have -eq $sha256) {
        Write-Answer 'present'
        exit 0
    }
    if ($null -eq $have) {
        Write-Envelope 'setup.download_failed' "$path could not be read to check its SHA-256: close what holds it open, then run this again" ([ordered]@{ url = $url; reason = "$path could not be read" })
        exit 1
    }
    Write-Envelope 'setup.vhd_hash_mismatch' "$path has the size of the Windows Server 2022 evaluation VHD but SHA-256 $have, not ${sha256}: it is not that file (damaged, replaced or another file). Nothing was changed: delete it and run this again to download it afresh, or give -Destination on another folder" ([ordered]@{ expected_sha256 = $sha256; got_sha256 = $have; path = $path; kept = $true })
    exit 1
}
# A VHD downloaded before through a browser: any *.vhd of exactly the evaluation's size and SHA-256 in the user's
# Downloads folder, whatever its file name. A size-only match is passed over (it may be a partial or another file).
# The Downloads known folder as Explorer keeps it (a user may have moved it to another drive), environment variables
# expanded; else %USERPROFILE%\Downloads.
function Get-DownloadsFolder {
    $key = if ($env:DESKCHECK_SETUP_VHD_SHELL_FOLDERS) { $env:DESKCHECK_SETUP_VHD_SHELL_FOLDERS } else {
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders' }
    try {
        $value = (Get-ItemProperty -LiteralPath $key -Name '{374DE290-123F-4565-9164-39C4925E467B}' -ErrorAction Stop).'{374DE290-123F-4565-9164-39C4925E467B}'
        if ($value) { return [Environment]::ExpandEnvironmentVariables([string]$value) }
    }
    catch { }
    $userProfile = if ($env:USERPROFILE) { $env:USERPROFILE } else { [Environment]::GetFolderPath('UserProfile') }
    [IO.Path]::Combine($userProfile, 'Downloads')
}
$downloads = if ($env:DESKCHECK_SETUP_VHD_LOOK_IN) { $env:DESKCHECK_SETUP_VHD_LOOK_IN } else { Get-DownloadsFolder }
if (-not $PSBoundParameters.ContainsKey('Destination') -and (Test-Path -LiteralPath $downloads -PathType Container)) {
    # -Filter matches a file's 8.3 name too (a.vhdx is A~1.VHD), so the extension is checked as well.
    $found = @(Get-ChildItem -LiteralPath $downloads -Filter '*.vhd' -File -ErrorAction SilentlyContinue |
            Where-Object { $_.Extension -eq '.vhd' -and $_.Length -eq $size } | Sort-Object Name)
    foreach ($candidate in $found) {
        $have = Get-VhdSha256 $candidate.FullName
        if ($have -eq $sha256) {
            $path = $candidate.FullName
            Write-Answer 'present'
            exit 0
        }
        if ($null -eq $have) {
            [Console]::Error.WriteLine("$($candidate.FullName) could not be read to check its SHA-256 (held open?): passed over")
        }
    }
}
if ($Mode -eq 'Show') {
    Write-Answer 'download'
    exit 0
}

$folder = Split-Path -Parent $path
$part = $path + '.part'
# A .part an earlier run left (killed mid-download) is not this run's: it goes first, and its bytes count as free.
# One another Write still downloads into is held open, and its removal fails.
if (Test-Path -LiteralPath $part) {
    try { Remove-Item -LiteralPath $part -Force }
    catch {
        $busy = $false
        for ($e = $_.Exception; $e; $e = $e.InnerException) { if ($e -is [IO.IOException]) { $busy = $true } }
        if ($busy) {
            Write-Envelope 'setup.download_busy' "a download into $part is running already; wait for it or stop it" ([ordered]@{ path = $part })
        }
        else {
            Write-Envelope 'setup.download_failed' "the stale $part could not be removed: $($_.Exception.Message)" ([ordered]@{ url = $url; reason = $_.Exception.Message })
        }
        exit 1
    }
}
# The drive must hold the VHD and a margin, or the download fails only after hours. A drive whose free
# space cannot be read (a UNC share) is not checked.
[long]$needed = $size + [Math]::Min([long]1GB, $size)
$free = $null
if ($env:DESKCHECK_SETUP_VHD_FREE_BYTES) { $free = [long]$env:DESKCHECK_SETUP_VHD_FREE_BYTES }
else {
    try { $free = (New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($path))).AvailableFreeSpace } catch { $free = $null }
}
if ($null -ne $free -and $free -lt $needed) {
    Write-Envelope 'setup.vhd_no_space' "the drive of $folder has $free bytes free; the Windows Server evaluation VHD needs $needed (its $size bytes and a margin): free space there, or run this again with -Destination on a drive with room" ([ordered]@{ destination = $folder; free_bytes = $free; needed_bytes = $needed })
    exit 1
}
# This run's .part goes when the download is refused; one it cannot remove (another program holds it open) is named on
# stderr, and the next Write removes it first.
function Remove-Part {
    Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $part) {
        [Console]::Error.WriteLine("$part could not be removed (held open?): delete it, or the next Write removes it first")
    }
}
# A folder this run makes for the download goes again when the download is refused and leaves it empty.
$madeFolder = -not (Test-Path -LiteralPath $folder)
function Remove-MadeFolder {
    if ($madeFolder -and (Test-Path -LiteralPath $folder) -and -not @(Get-ChildItem -LiteralPath $folder -Force).Count) {
        Remove-Item -LiteralPath $folder -Force -ErrorAction SilentlyContinue
    }
}
try {
    New-Item -ItemType Directory -Force -Path $folder | Out-Null
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $client = New-Object Net.WebClient
    $client.Headers['User-Agent'] = 'Deskcheck-setup'
    $client.DownloadFile($url, $part)
}
catch {
    Remove-Part
    Remove-MadeFolder
    $reason = $_.Exception.Message
    for ($e = $_.Exception; $e; $e = $e.InnerException) { $reason = $e.Message }
    Write-Envelope 'setup.download_failed' "the Windows Server evaluation VHD did not download: $reason" ([ordered]@{ url = $url; reason = $reason })
    exit 1
}
$got = (Get-Item -LiteralPath $part).Length
if ($got -ne $size) {
    Remove-Part
    Remove-MadeFolder
    Write-Envelope 'setup.vhd_size_mismatch' "the download is $got bytes, not the $size of the Windows Server 2022 evaluation VHD; Microsoft may have changed the file behind the link: download it from the Evaluation Center by hand and give its path" ([ordered]@{ url = $url; expected_bytes = $size; got_bytes = $got })
    exit 1
}
# The bytes: Microsoft publishes no hash, so the one measured on 2026-12-19 is the check (the size passed first, and
# costs nothing). A download that differs is removed, as a size mismatch is. One that cannot be read has no hash to
# compare: it is kept, as an unreadable file at the destination is, and the next Write removes it first.
$gotHash = Get-VhdSha256 $part
if ($null -eq $gotHash) {
    Write-Envelope 'setup.download_failed' "the download $part could not be read to check its SHA-256: close what holds it open, then run this again" ([ordered]@{ url = $url; reason = "$part could not be read" })
    exit 1
}
if ($gotHash -ne $sha256) {
    Remove-Part
    Remove-MadeFolder
    Write-Envelope 'setup.vhd_hash_mismatch' "the download has SHA-256 $gotHash, not the $sha256 of the Windows Server 2022 evaluation VHD, and was removed; Microsoft may have replaced the file behind the link, or the transfer was damaged: run this again, and if it repeats, download it from the Evaluation Center by hand and give its path" ([ordered]@{ expected_sha256 = $sha256; got_sha256 = $gotHash; path = $part; kept = $false })
    exit 1
}
if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }
Move-Item -LiteralPath $part -Destination $path
Write-Answer 'downloaded'
exit 0
