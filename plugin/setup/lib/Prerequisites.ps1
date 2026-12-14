# Reads and checks a project's gui-tests\prerequisites.json (schema 2, and schema 1 still). Defines functions only;
# New-DeskcheckGolden.ps1 and Get-DeskcheckFleetState.ps1 dot-source it beside SetupCommon.ps1.

function Get-PrereqProp($Object, [string]$Name) {
    if ($null -eq $Object) { return $null }
    $p = $Object.PSObject.Properties[$Name]
    if ($p) { $p.Value } else { $null }
}

# 'installer' in the file is one {url|file, sha256} object or a list of them; here it is always a list, in order. A
# key whose value is null is absent ("url": null beside a file is a file installer). The shape checks here and below
# test the PSCustomObject type itself: -is [pscustomobject] is -is [psobject], which also holds the strings and
# numbers ConvertFrom-Json gives.
function ConvertTo-PrereqInstallers($Installer) {
    $out = @()
    foreach ($i in @($Installer | Where-Object { $null -ne $_ })) {
        if ($i -isnot [System.Management.Automation.PSCustomObject]) { $out += [pscustomobject]@{ invalid = [string]$i }; continue }
        $o = [ordered]@{}
        foreach ($name in 'url', 'file', 'sha256') {
            if ($i.PSObject.Properties[$name] -and $null -ne $i.$name) { $o[$name] = [string]$i.$name }
        }
        $out += [pscustomobject]$o
    }
    , $out
}

function ConvertTo-PrereqEntry($Raw) {
    $e = [ordered]@{}
    if ($Raw -isnot [System.Management.Automation.PSCustomObject]) { return [pscustomobject]@{ invalid = [string]$Raw; installers = @() } }
    foreach ($p in $Raw.PSObject.Properties) {
        if ($p.Name -eq 'installer') { continue }
        $e[$p.Name] = $p.Value
    }
    $e['installers'] = (ConvertTo-PrereqInstallers (Get-PrereqProp $Raw 'installer'))
    [pscustomobject]$e
}

# schema 0 = no file (or one that does not parse: .error says why; Test-AppPrerequisites reports it). Throws nothing.
function Read-AppPrerequisites([string]$Root) {
    $empty = [ordered]@{ schema = 0; databases = @(); other = @(); gui_user_given = $false; gui_user = $null; error = $null }
    $file = Join-Path $Root 'gui-tests\prerequisites.json'
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { return [pscustomobject]$empty }
    try {
        $json = [IO.File]::ReadAllText($file) | ConvertFrom-Json
        if ($json -isnot [System.Management.Automation.PSCustomObject]) { throw 'the top level is not an object' }
        $id = [string](Get-PrereqProp $json 'schema')
        $databases = @()
        if ($id -eq 'deskcheck.app-prerequisites/2') {
            $schema = 2
            $databases = @(@(Get-PrereqProp $json 'databases') | Where-Object { $null -ne $_ } | ForEach-Object { ConvertTo-PrereqEntry $_ })
        }
        elseif ($id -eq 'deskcheck.app-prerequisites/1') {
            $schema = 1
            $db = Get-PrereqProp $json 'database'
            if ($null -ne $db) { $databases = @(ConvertTo-PrereqEntry $db) }
        }
        else { throw "the schema is '$id', not deskcheck.app-prerequisites/1 or /2" }
        $other = @(@(Get-PrereqProp $json 'other') | Where-Object { $null -ne $_ } | ForEach-Object { ConvertTo-PrereqEntry $_ })
        # gui_user: kept as written, so a value that is not a string, or null, is refused rather than read as standard.
        $guiUserProp = $json.PSObject.Properties['gui_user']
        [pscustomobject][ordered]@{ schema = $schema; databases = $databases; other = $other
            gui_user_given = ($null -ne $guiUserProp); gui_user = $(if ($guiUserProp) { $guiUserProp.Value } else { $null }); error = $null }
    }
    catch {
        $empty['error'] = "gui-tests\prerequisites.json is not readable: $($_.Exception.Message)"
        [pscustomobject]$empty
    }
}

function Get-EngineMinimum([string]$Engine) {
    switch ($Engine) {
        'postgresql' { '13.0' }
        'firebird' { '3.0' }
        default { $null }
    }
}

# Negative, zero or positive. major.minor numerically, then the rest dot-segment by dot-segment: both numeric
# compares as numbers (so 4.0.7 < 4.0.10), otherwise ordinal. A version that does not start major.minor compares
# ordinal as a whole.
function Compare-EngineVersion([string]$A, [string]$B) {
    $ra = [regex]::Match($A, '^(\d+)\.(\d+)(.*)$')
    $rb = [regex]::Match($B, '^(\d+)\.(\d+)(.*)$')
    if (-not ($ra.Success -and $rb.Success)) { return [string]::CompareOrdinal($A, $B) }
    foreach ($i in 1, 2) {
        $c = ([bigint]$ra.Groups[$i].Value).CompareTo([bigint]$rb.Groups[$i].Value)
        if ($c -ne 0) { return $c }
    }
    $sa = @($ra.Groups[3].Value -split '\.')
    $sb = @($rb.Groups[3].Value -split '\.')
    for ($i = 0; $i -lt [Math]::Max($sa.Count, $sb.Count); $i++) {
        if ($i -ge $sa.Count) { return -1 }
        if ($i -ge $sb.Count) { return 1 }
        if ($sa[$i] -match '^\d+$' -and $sb[$i] -match '^\d+$') { $c = ([bigint]$sa[$i]).CompareTo([bigint]$sb[$i]) }
        else { $c = [string]::CompareOrdinal($sa[$i], $sb[$i]) }
        if ($c -ne 0) { return $c }
    }
    0
}

function Test-PrereqFileInside([string]$File, [string]$Root) {
    if ([string]::IsNullOrWhiteSpace($File)) { return $false }
    # A trailing separator names a folder, not a file.
    if ($File -match '[\\/]\s*$') { return $false }
    try {
        $base = [IO.Path]::GetFullPath($Root).TrimEnd('\') + '\'
        $full = [IO.Path]::GetFullPath([IO.Path]::Combine($base, $File))
        # A real leaf beyond the base: the project folder itself is not an installer.
        $full.StartsWith($base, [StringComparison]::OrdinalIgnoreCase) -and $full.Length -gt $base.Length
    }
    catch { $false }
}

# A url as logs and step texts print it: without its query and fragment, which may hold a signed token, and without
# any user info before the host, which may hold a password. The guest still downloads the whole url. A url .NET
# cannot read is not shown at all: where its user info ends cannot be told (https://user:pa/ss@host/...).
function Get-PrereqLogUrl([string]$Url) {
    $uri = $null
    if (-not [Uri]::TryCreate($Url, [UriKind]::Absolute, [ref]$uri)) { return '(a url that is not shown)' }
    $cut = $Url.IndexOfAny([char[]]'?#')
    if ($cut -ge 0) { $Url = $Url.Substring(0, $cut) }
    $Url -replace '^([a-zA-Z][a-zA-Z0-9+.-]*://)[^/]*@', '$1'
}

function Test-PrereqUrlReadable([string]$Url) {
    $uri = $null
    [Uri]::TryCreate($Url, [UriKind]::Absolute, [ref]$uri)
}

# True when a url names a user (and maybe a password) before its host: https://user:secret@host/...
function Test-PrereqUrlUserInfo([string]$Url) {
    $uri = $null
    if ([Uri]::TryCreate($Url, [UriKind]::Absolute, [ref]$uri)) { return [bool]$uri.UserInfo }
    # Not a url .NET reads: an @ before the first / after the scheme is user info all the same.
    $Url -match '^[a-z]+://[^/]*@'
}

# The database servers Deskcheck's engine drivers install. sqlite is a file database: the application ships its library,
# and Deskcheck installs nothing for it.
$PrereqServerEngines = @('sqlserver', 'mariadb', 'postgresql', 'firebird')

# True for a database entry the application embeds (mode embedded, only firebird): its engine DLLs ship beside the
# application, so no golden or fleet-state step installs, records or compares a server for it. The one place that decides.
function Test-PrereqEmbedded($Entry) {
    if ($null -eq $Entry) { return $false }
    ([string](Get-PrereqProp $Entry 'mode') -ceq 'embedded') -and ([string](Get-PrereqProp $Entry 'engine') -eq 'firebird')
}

# The file name an installer is saved and run under: the last segment of a url's path (never its query), or a file's
# own name; '' when there is none (https://host/fwlink/?linkid=1).
function Get-PrereqInstallerLeaf($Installer) {
    $url = Get-PrereqProp $Installer 'url'
    if ($null -ne $url) {
        $uri = $null
        if (-not [Uri]::TryCreate([string]$url, [UriKind]::Absolute, [ref]$uri)) { return '' }
        return [Uri]::UnescapeDataString($uri.AbsolutePath.Substring($uri.AbsolutePath.LastIndexOf('/') + 1))
    }
    $file = [string](Get-PrereqProp $Installer 'file')
    [IO.Path]::GetFileName($file.Replace('/', '\'))
}

# Why an installer's file name cannot be run, or $null. A server's driver runs an .exe or an .msi, and Windows runs a
# file by its extension: a url whose path ends in a web page (getfile.jsp, a fwlink) would be saved under that name.
function Get-PrereqLeafProblem($Installer, [bool]$Server) {
    $leaf = Get-PrereqInstallerLeaf $Installer
    $ext = [IO.Path]::GetExtension($leaf).ToLowerInvariant()
    if ($Server) {
        if ($ext -notin '.exe', '.msi') {
            return "names no .exe or .msi file (a url must end in the installer's own file name, not a download page or a query; download it into the project and name it as a file installer otherwise)"
        }
        return $null
    }
    if (-not $ext -or $ext -in '.jsp', '.php', '.asp', '.aspx', '.cgi', '.htm', '.html', '.pl') {
        return "has no file name with an extension (a url must end in the installer's own file name, not a download page or a query; download it into the project and name it as a file installer otherwise)"
    }
    $null
}

# What an other entry runs, as one hash (SHA-256, lower-case hex): its installers (url or file, sha256) and its how.
# The golden records it, so a changed command or installer is a changed golden although name and version stay.
function Get-PrereqSetupHash($Entry) {
    $installers = @(@(Get-PrereqProp $Entry 'installers') | Where-Object { $null -ne $_ } | ForEach-Object {
            [ordered]@{ url = [string](Get-PrereqProp $_ 'url'); file = [string](Get-PrereqProp $_ 'file')
                sha256 = ([string](Get-PrereqProp $_ 'sha256')).ToLowerInvariant() } })
    $text = ConvertTo-Json -Compress -Depth 4 -InputObject ([ordered]@{ installers = $installers; how = ([string](Get-PrereqProp $Entry 'how')).Trim() })
    $sha = [Security.Cryptography.SHA256]::Create()
    -join ($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($text)) | ForEach-Object { $_.ToString('x2') })
}

# A database entry's client as the golden records and compares it: '<library> <version>', or $null for none.
function Get-PrereqClientText($Client) {
    if ($null -eq $Client) { return $null }
    ('{0} {1}' -f ([string](Get-PrereqProp $Client 'library')).Trim(), ([string](Get-PrereqProp $Client 'version')).Trim())
}

# A client as step 5 checks it (provision's Test-ClientLibrary): the library found ignoring case, and the file version
# compared on its first three parts as numbers. Two clients with one key are one check: 'fbclient.dll 4.0.7'.
function Get-PrereqClientKey($Client) {
    if ($null -eq $Client) { return $null }
    $parts = @(([regex]::Match(([string](Get-PrereqProp $Client 'version')).Trim(), '^\d+(\.\d+){0,2}')).Value.Split('.') |
            Where-Object { $_ -ne '' } | ForEach-Object { [string][bigint]$_ })
    ('{0} {1}' -f ([string](Get-PrereqProp $Client 'library')).Trim().ToLowerInvariant(), ($parts -join '.'))
}

# The problems of one entry, each line naming it.
function Test-PrereqEntry($Entry, [string]$Label, [bool]$IsDatabase, [string]$Root) {
    $problems = @()
    if ($null -ne (Get-PrereqProp $Entry 'invalid')) { return @("$Label is not an object") }
    $engine = [string](Get-PrereqProp $Entry 'engine')
    $version = [string](Get-PrereqProp $Entry 'version')
    if ($version -notmatch '^\d+\.\d+') {
        $problems += "$Label has version '$version'; it must start with major.minor (for example 4.0 or 4.0.7.3271)"
    }
    elseif ($IsDatabase -and -not (Test-PrereqEmbedded $Entry)) {
        # The minimum is the server version Deskcheck's engine driver talks to; an embedded engine ships with the
        # application and Deskcheck only copies its database file, so any version is fine.
        $min = Get-EngineMinimum ([string](Get-PrereqProp $Entry 'engine'))
        if ($min -and (Compare-EngineVersion $version $min) -lt 0) {
            $problems += "$Label version $version is below the minimum $min that Deskcheck supports"
        }
    }
    if ($IsDatabase -and $null -ne (Get-PrereqProp $Entry 'how')) {
        $problems += "$Label has 'how'; a database server is installed by Deskcheck's engine driver, only an 'other' entry has 'how'"
    }
    if (-not $IsDatabase -and [string]::IsNullOrWhiteSpace([string](Get-PrereqProp $Entry 'how'))) {
        $problems += "$Label has no how (the command that installs it in the guest, with `$Installer the checked installer); without one nothing installs it"
    }
    $mode = Get-PrereqProp $Entry 'mode'
    if ($null -ne $mode) {
        if (-not $IsDatabase) { $problems += "$Label has 'mode'; only a database entry has one" }
        elseif ([string]$mode -cne 'embedded') { $problems += "$Label has mode '$mode'; the only mode is 'embedded' (leave 'mode' out for a database server Deskcheck installs)" }
        elseif ($engine -ne 'firebird') { $problems += "$Label has mode 'embedded', which only a firebird entry can have; $engine is installed as a server" }
        else {
            # An embedded database: the engine DLLs ship beside the application, so nothing is installed or checked.
            if (@(Get-PrereqProp $Entry 'installers').Count) { $problems += "$Label has mode 'embedded' and an installer, but an embedded database needs no installer: the application ships the engine, Deskcheck installs no server for it" }
            if ($null -ne (Get-PrereqProp $Entry 'client')) { $problems += "$Label has mode 'embedded' and a client, but an embedded database has no server whose client the golden could check" }
            return $problems
        }
        if ($problems.Count) { return $problems }
    }
    if ($engine -eq 'sqlite') {
        # A file database: nothing to install, no client to check.
        if (@(Get-PrereqProp $Entry 'installers').Count) { $problems += "$Label has an installer, but needs no installer: sqlite is a file database, Deskcheck installs no server for it" }
        if ($null -ne (Get-PrereqProp $Entry 'client')) { $problems += "$Label has a client, but sqlite has no server whose client the golden could check; the application ships its sqlite library" }
        return $problems
    }
    # client is optional (null is none); when given, provision needs both fields, so they are checked here, on the host.
    $client = Get-PrereqProp $Entry 'client'
    if ($IsDatabase -and $null -ne $client) {
        if ($client -isnot [System.Management.Automation.PSCustomObject]) { $problems += "$Label client is not an object {library, version}" }
        else {
            if ([string]::IsNullOrWhiteSpace([string](Get-PrereqProp $client 'library'))) { $problems += "$Label client has no library (the file name, for example fbclient.dll)" }
            $cv = [string](Get-PrereqProp $client 'version')
            if ($cv -notmatch '^\d+\.\d+\.\d+') {
                $problems += "$Label client has version '$cv'; it must start with major.minor.build (for example 4.0.7), the part of the file version the golden compares"
            }
        }
    }
    $installers = @(Get-PrereqProp $Entry 'installers')
    if (-not $installers.Count) { $problems += "$Label has no installer" }
    $problems += Test-PrereqInstallers $installers $Label $IsDatabase $Root
    $problems
}

# The problems of an entry's installers, each line naming the entry and the installer's place in its list.
function Test-PrereqInstallers($Installers, [string]$Label, [bool]$IsDatabase, [string]$Root) {
    $problems = @()
    $n = 0
    foreach ($i in @($Installers)) {
        $n++
        $at = "$Label installer $n"
        if ($null -ne (Get-PrereqProp $i 'invalid')) { $problems += "$at is not an object"; continue }
        $url = Get-PrereqProp $i 'url'
        $file = Get-PrereqProp $i 'file'
        if ($null -ne $url -and $null -ne $file) { $problems += "$at has both url and file; give one" }
        elseif ($null -eq $url -and $null -eq $file) { $problems += "$at has neither url nor file" }
        elseif (($null -ne $url -and [string]::IsNullOrWhiteSpace($url)) -or ($null -ne $file -and [string]::IsNullOrWhiteSpace($file))) {
            $problems += "$at has a blank url or file"
        }
        elseif ($null -ne $url -and -not (Test-PrereqUrlReadable $url)) {
            # Not repeated: in a url .NET cannot read, a password may run past where its user info seems to end.
            $problems += "$at url is not a url .NET reads (a character in it must be percent-encoded, for example / or a space); it is not shown here"
        }
        elseif ($null -ne $url -and (Test-PrereqUrlUserInfo $url)) {
            # Before the https check, and named without the url: the user info is a password, whatever the scheme,
            # and this line goes into a refusal and a log.
            $problems += "$at url carries a user name or password before its host; no credential goes into prerequisites.json (use a url that needs none, or a file installer)"
        }
        elseif ($null -ne $url -and $url -notmatch '^https://[^/\s]+') { $problems += "$at url '$(Get-PrereqLogUrl $url)' is not an https address" }
        elseif ($null -ne $file -and -not (Test-PrereqFileInside $file $Root)) { $problems += "$at file '$file' is not inside the project" }
        else {
            $leaf = Get-PrereqLeafProblem $i $IsDatabase
            if ($leaf) { $problems += "$at $leaf" }
        }
        if ([string](Get-PrereqProp $i 'sha256') -notmatch '^[0-9a-fA-F]{64}$') { $problems += "$at sha256 is not 64 hex characters" }
    }
    $problems
}

# The GUI user the project needs on a fleet lane: 'standard' (also with no gui_user, or no file) or
# 'administrator'; $null for any other value (Test-AppPrerequisites names it). Case and spaces count.
function Get-PrereqGuiUser($Prerequisites) {
    if (-not $Prerequisites.gui_user_given) { return 'standard' }
    $value = $Prerequisites.gui_user
    if ($value -is [string] -and ($value -ceq 'standard' -or $value -ceq 'administrator')) { return $value }
    $null
}

# The problem of a gui_user, $null when fine.
function Get-PrereqGuiUserProblem($Prerequisites) {
    if (-not $Prerequisites.gui_user_given) { return $null }
    if ($Prerequisites.schema -ne 2) {
        return "gui_user is read in schema 2 only (deskcheck.app-prerequisites/2); this file is schema $($Prerequisites.schema)"
    }
    if ($null -eq (Get-PrereqGuiUser $Prerequisites)) {
        $shown = if ($null -eq $Prerequisites.gui_user) { 'null' } else { "'$($Prerequisites.gui_user)'" }
        return "gui_user is $shown; it is 'standard' or 'administrator' (lower case, no spaces)"
    }
    $null
}

# The problems, empty = fine. Schema 1 is a notice, not a refusal (the caller reads .schema for it), with two
# exceptions that would otherwise go unseen: an engine Deskcheck does not know (every later step skips it), and an
# other installer that the golden downloads and runs all the same.
function Test-AppPrerequisites($Prerequisites, [string]$Root) {
    $problems = @()
    if ($Prerequisites.error) { return @([string]$Prerequisites.error) }
    $guiUserProblem = Get-PrereqGuiUserProblem $Prerequisites
    if ($guiUserProblem) { $problems += $guiUserProblem }
    if ($Prerequisites.schema -eq 1) {
        foreach ($d in @($Prerequisites.databases)) {
            $engine = [string](Get-PrereqProp $d 'engine')
            if ($engine -and ($PrereqServerEngines + 'sqlite') -notcontains $engine) {
                $problems += "$engine is not an engine Deskcheck installs ($(($PrereqServerEngines + 'sqlite') -join ', '))"
            }
        }
        $n = 0
        foreach ($o in @($Prerequisites.other)) {
            $n++
            $name = [string](Get-PrereqProp $o 'name')
            $label = if ($name) { "other '$name'" } else { "other entry $n" }
            $problems += Test-PrereqInstallers @(Get-PrereqProp $o 'installers') $label $false $Root
        }
        return $problems | Where-Object { $_ }
    }
    if ($Prerequisites.schema -ne 2) { return @() }
    $n = 0
    foreach ($d in @($Prerequisites.databases)) {
        $n++
        $engine = [string](Get-PrereqProp $d 'engine')
        $label = if ($engine) { "database '$engine'" } else { "database entry $n" }
        if (-not $engine -and $null -eq (Get-PrereqProp $d 'invalid')) { $problems += "$label has no engine" }
        elseif ($engine -and ($PrereqServerEngines + 'sqlite') -notcontains $engine) {
            # Every later step skips an engine outside these, so a misspelled one would install nothing without a word.
            $problems += "$engine is not an engine Deskcheck installs ($(($PrereqServerEngines + 'sqlite') -join ', '))"
            continue
        }
        $problems += Test-PrereqEntry $d $label $true $Root
    }
    $n = 0
    foreach ($o in @($Prerequisites.other)) {
        $n++
        $name = [string](Get-PrereqProp $o 'name')
        $label = if ($name) { "other '$name'" } else { "other entry $n" }
        if (-not $name -and $null -eq (Get-PrereqProp $o 'invalid')) { $problems += "$label has no name" }
        $problems += Test-PrereqEntry $o $label $false $Root
    }
    $problems | Where-Object { $_ }
}
