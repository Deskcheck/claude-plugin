# Functions only (dot-sourced by Get-DeskcheckProjectFacts.ps1): what a Delphi project needs from the machine - the
# compiler version its .dproj builds with, whether that compiler is installed, the component packages it lacks, and
# the ANSI code page its sources are in. Registry and file reads sit in small functions so a test can Mock them.

# Package version -> Delphi name, and the BDS registry key of that version (under HKCU:\Software\<vendor>\BDS).
$script:DelphiVersions = [ordered]@{
    '140' = @{ name = '2010'; key = 'CodeGear\BDS\7.0' }
    '150' = @{ name = 'XE'; key = 'Embarcadero\BDS\8.0' }
    '160' = @{ name = 'XE2'; key = 'Embarcadero\BDS\9.0' }
    '170' = @{ name = 'XE3'; key = 'Embarcadero\BDS\10.0' }
    '180' = @{ name = 'XE4'; key = 'Embarcadero\BDS\11.0' }
    '190' = @{ name = 'XE5'; key = 'Embarcadero\BDS\12.0' }
    '200' = @{ name = 'XE6'; key = 'Embarcadero\BDS\14.0' }
    '210' = @{ name = 'XE7'; key = 'Embarcadero\BDS\15.0' }
    '220' = @{ name = 'XE8'; key = 'Embarcadero\BDS\16.0' }
    '230' = @{ name = '10 Seattle'; key = 'Embarcadero\BDS\17.0' }
    '240' = @{ name = '10.1 Berlin'; key = 'Embarcadero\BDS\18.0' }
    '250' = @{ name = '10.2 Tokyo'; key = 'Embarcadero\BDS\19.0' }
    '260' = @{ name = '10.3 Rio'; key = 'Embarcadero\BDS\20.0' }
    '270' = @{ name = '10.4 Sydney'; key = 'Embarcadero\BDS\21.0' }
    '280' = @{ name = '11'; key = 'Embarcadero\BDS\22.0' }
    '290' = @{ name = '12'; key = 'Embarcadero\BDS\23.0' }
    '370' = @{ name = '13'; key = 'Embarcadero\BDS\37.0' }
}

# ProjectVersion values that name one Delphi only. 12.0 (2009 or 2010) and the rest of the range are not listed:
# an unlisted value is `unknown`, never a guess.
$script:DelphiProjectVersions = @{ '13.4' = 160; '14.4' = 170; '14.6' = 180 }

# The package version a package name's suffix names (NNN, DNN or DNNR, RSNN), or $null: a suffix that maps to no
# entry of the version table says nothing.
function Get-DelphiPackageSuffix([string]$Name) {
    $number = $null
    if ($Name -match '(?i)RS(\d{2})$') { $number = [int]$Matches[1] * 10 }
    elseif ($Name -cmatch '(?<!\d)D(\d{2})R?$') { $number = [int]$Matches[1] * 10 }
    elseif ($Name -match '(?<!\d)(\d{3})$') { $number = [int]$Matches[1] }
    if ($null -ne $number -and $script:DelphiVersions.Contains([string]$number)) { return $number }
    $null
}

# The package version most of these suffixes name; $null when there are none or two versions tie.
function Get-MajorityPackage([int[]]$Suffixes) {
    if ($Suffixes.Count -eq 0) { return $null }
    $groups = @($Suffixes | Group-Object | Sort-Object -Property Count -Descending)
    if ($groups.Count -gt 1 -and $groups[0].Count -eq $groups[1].Count) { return $null }
    [int]$groups[0].Name
}

function Get-DelphiUsePackages($Dproj) {
    if (-not $Dproj) { return @() }
    $values = @($Dproj.SelectNodes("//*[local-name()='DCC_UsePackage']") | ForEach-Object { $_.InnerText })
    @(($values -join ';') -split ';' | ForEach-Object { $_.Trim() } | Where-Object { $_ -and $_ -notmatch '^\$\(' } | Select-Object -Unique)
}

# The PropertyGroups a Win32 build reads: unconditioned ones and those of Base and the configurations (Cfg_N), not a
# group for another platform (Win64, OSX, iOS, Android, Linux).
function Get-DelphiWin32Groups($Dproj) {
    if (-not $Dproj) { return @() }
    @($Dproj.SelectNodes("//*[local-name()='PropertyGroup']") | Where-Object {
            $condition = [string]$_.GetAttribute('Condition')
            $condition -notmatch '(?i)Win64|OSX|iOS|Android|Linux'
        })
}

# The flags a Win32 build of configuration $Config sets: Base and Base_Win32, the configuration's Cfg_N and every
# Cfg_N it inherits from (its declaration group sets each to true), each with its _Win32 flag. No $Config: the
# .dproj's default (`<Config Condition="'$(Config)'==''">`), the configuration the IDE builds when none is named.
function Get-DelphiConfigFlags($Dproj, [string]$Config = '') {
    $flags = @('Base', 'Base_Win32')
    if (-not $Dproj) { return $flags }
    if (-not $Config) {
        $Config = @($Dproj.SelectNodes("//*[local-name()='Config']") |
                Where-Object { [string]$_.GetAttribute('Condition') -match "'\`$\(Config\)'\s*==\s*''" } |
                ForEach-Object { $_.InnerText.Trim() } | Where-Object { $_ })[0]
    }
    if (-not $Config) { return $flags }
    $declares = "'\`$\(Config\)'\s*==\s*'" + [regex]::Escape($Config) + "'"
    foreach ($g in @($Dproj.SelectNodes("//*[local-name()='PropertyGroup']"))) {
        if ([string]$g.GetAttribute('Condition') -notmatch $declares) { continue }
        foreach ($n in @($g.ChildNodes | Where-Object { $_.LocalName -match '^(Base|Cfg_\d+)$' -and $_.InnerText.Trim() -eq 'true' })) {
            $flags += @($n.LocalName, ($n.LocalName + '_Win32'))
        }
    }
    @($flags | Select-Object -Unique)
}

# The PropertyGroups a Win32 build of configuration $Config reads (default: the .dproj's default configuration):
# unconditioned groups and those whose condition names a flag of that configuration's chain (Get-DelphiConfigFlags).
# A group of another configuration (Release when Debug is built) or another platform (Win64) is left out.
function Get-DelphiConfigChainGroups($Dproj, [string]$Config = '') {
    if (-not $Dproj) { return @() }
    $flags = @(Get-DelphiConfigFlags $Dproj $Config)
    @(Get-DelphiWin32Groups $Dproj | Where-Object {
            $condition = [string]$_.GetAttribute('Condition')
            if (-not $condition.Trim()) { return $true }
            $names = @([regex]::Matches($condition, '\$\((\w+)\)') | ForEach-Object { $_.Groups[1].Value } |
                    Where-Object { $_ -notin @('Config', 'Platform') })
            @($names | Where-Object { $flags -contains $_ }).Count -gt 0
        })
}

# Whether the Win32 build links runtime packages: UsePackages true in a group it reads. No UsePackages at all is the
# IDE's default, a static link (no .bpl is loaded, so no package can be missing at run time).
function Test-DelphiUsesRuntimePackages($Dproj) {
    foreach ($g in @(Get-DelphiWin32Groups $Dproj)) {
        foreach ($n in @($g.ChildNodes | Where-Object { $_.LocalName -eq 'UsePackages' })) {
            if ($n.InnerText.Trim() -eq 'true') { return $true }
        }
    }
    $false
}

# The runtime packages of the Win32 build: DCC_UsePackage of the groups it reads, macros left out.
function Get-DelphiWin32UsePackages($Dproj) {
    $values = @(foreach ($g in @(Get-DelphiWin32Groups $Dproj)) {
            @($g.ChildNodes | Where-Object { $_.LocalName -eq 'DCC_UsePackage' } | ForEach-Object { $_.InnerText })
        })
    @(($values -join ';') -split ';' | ForEach-Object { $_.Trim() } | Where-Object { $_ -and $_ -notmatch '^\$\(' } | Select-Object -Unique)
}

# The package names (file names without .dpk) the project tree builds itself.
function Get-DelphiTreePackages([string]$ProjectRoot) {
    if (-not $ProjectRoot -or -not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) { return @() }
    @(Get-ChildItem -LiteralPath $ProjectRoot -Recurse -File -Filter '*.dpk' -ErrorAction SilentlyContinue |
            ForEach-Object { [IO.Path]::GetFileNameWithoutExtension($_.Name) })
}

# The Delphi a .dproj builds with. Suffixed rtl/vcl packages win; else the third-party packages' suffixes by
# majority; else ProjectVersion where it names one Delphi; else unknown.
function Get-DelphiVersionFromDproj($Dproj) {
    $unknown = [pscustomobject]@{ version = 'unknown'; package = $null; source = 'none' }
    if (-not $Dproj) { return $unknown }
    $packages = @(Get-DelphiUsePackages $Dproj)
    $core = @($packages | Where-Object { $_ -match '(?i)^(rtl|vcl)\d{3}$' } | ForEach-Object { Get-DelphiPackageSuffix $_ } | Where-Object { $null -ne $_ })
    $other = @($packages | Where-Object { $_ -notmatch '(?i)^(rtl|vcl)\d{3}$' } | ForEach-Object { Get-DelphiPackageSuffix $_ } | Where-Object { $null -ne $_ })
    $suffixes = @(if ($core.Count -gt 0) { $core } else { $other })
    if ($suffixes.Count -gt 0) {
        $package = Get-MajorityPackage ([int[]]$suffixes)
        if ($null -eq $package) { return [pscustomobject]@{ version = 'unknown'; package = $null; source = 'packages' } }
        return [pscustomobject]@{ version = $script:DelphiVersions[[string]$package].name; package = $package; source = 'packages' }
    }
    $pv = @($Dproj.SelectNodes("//*[local-name()='ProjectVersion']") | ForEach-Object { $_.InnerText.Trim() })[0]
    if ($pv -and $script:DelphiProjectVersions.ContainsKey($pv)) {
        $package = $script:DelphiProjectVersions[$pv]
        return [pscustomobject]@{ version = $script:DelphiVersions[[string]$package].name; package = $package; source = 'ProjectVersion' }
    }
    $unknown
}

# --- machine reads (Mocked in tests) -------------------------------------------------------------------------------

# The value under HKCU\Software\<Key>; with -Machine, when HKCU has none, HKLM\SOFTWARE\WOW6432Node\<Key> and then
# HKLM\SOFTWARE\<Key> (an account that never started the IDE has no HKCU key).
function Get-DelphiRegistryValue([string]$Key, [string]$Name, [string]$SubKey = '', [switch]$Machine) {
    $tail = $Key + $(if ($SubKey) { '\' + $SubKey } else { '' })
    $roots = @('HKCU:\Software\')
    if ($Machine) { $roots += @('HKLM:\SOFTWARE\WOW6432Node\', 'HKLM:\SOFTWARE\') }
    foreach ($root in $roots) {
        try {
            $item = Get-ItemProperty -LiteralPath ($root + $tail) -Name $Name -ErrorAction Stop
            $value = $item.$Name
            if ($value) { return [string]$value }
        }
        catch { }
    }
    $null
}

# The folder under Documents (public and per-user) that holds this version's Dcp and settings: RAD Studio\<n>.0 up
# to XE5 (BDS 12.0), Embarcadero\Studio\<n>.0 from XE6 (BDS 14.0).
function Get-DelphiStudioFolder([int]$Package) {
    $bds = ($script:DelphiVersions[[string]$Package].key -split '\\')[-1]
    if ($Package -lt 200) { return 'RAD Studio\' + $bds }
    'Embarcadero\Studio\' + $bds
}

# Whether the compiler of this package version is on the machine: the BDS key's RootDir, then bin\dcc32.exe.
function Find-DelphiCompiler([int]$Package) {
    $none = [pscustomobject]@{ present = $false; root = $null; dcc32 = $null }
    if (-not $script:DelphiVersions.Contains([string]$Package)) { return $none }
    $root = Get-DelphiRegistryValue $script:DelphiVersions[[string]$Package].key 'RootDir' -Machine
    if (-not $root) { return $none }
    $dcc = Join-Path $root 'bin\dcc32.exe'
    if (-not (Test-Path -LiteralPath $dcc -PathType Leaf)) { return [pscustomobject]@{ present = $false; root = $root; dcc32 = $null } }
    [pscustomobject]@{ present = $true; root = $root; dcc32 = $dcc }
}

# The variables set in the IDE (Tools > Options > Environment Variables) of this version: name -> value, from
# HKCU\Software\<BDS key>\Environment Variables.
function Get-DelphiIdeEnvironment([int]$Package) {
    $result = @{}
    if (-not $script:DelphiVersions.Contains([string]$Package)) { return $result }
    try {
        $item = Get-ItemProperty -LiteralPath ('HKCU:\Software\' + $script:DelphiVersions[[string]$Package].key + '\Environment Variables') -ErrorAction Stop
        foreach ($p in @($item.PSObject.Properties)) {
            if ($p.Name -in @('PSPath', 'PSParentPath', 'PSChildName', 'PSDrive', 'PSProvider')) { continue }
            if ($null -ne $p.Value) { $result[$p.Name] = [string]$p.Value }
        }
    }
    catch { }
    $result
}

# The IDE library search path of this version (HKCU, else HKLM): $(BDS), $(BDSLIB), $(BDSCOMMONDIR), $(BDSUSERDIR),
# $(Platform), $(Config) and the IDE's own environment variables expanded. An entry that still holds `$(` names a
# folder this script cannot know; the caller treats the search as inconclusive.
function Get-DelphiLibrarySearchPath([int]$Package, [string]$BdsRoot) {
    if (-not $script:DelphiVersions.Contains([string]$Package)) { return @() }
    $entry = $script:DelphiVersions[[string]$Package]
    $raw = $null
    foreach ($sub in @('Library\Win32', 'Library')) {
        $raw = Get-DelphiRegistryValue $entry.key 'Search Path' $sub -Machine
        if ($raw) { break }
    }
    if (-not $raw) { return @() }
    Expand-DelphiLibraryPath $Package $BdsRoot $raw
}

# A library path value (`;`-separated) of this version with its macros expanded as Get-DelphiLibrarySearchPath says;
# an entry whose macro this script cannot know keeps its `$(`.
function Expand-DelphiLibraryPath([int]$Package, [string]$BdsRoot, [string]$raw) {
    if (-not $raw) { return @() }
    $entry = $script:DelphiVersions[[string]$Package]
    $studio = Get-DelphiStudioFolder $Package
    $common = Join-Path (Join-Path $env:PUBLIC 'Documents') $studio
    $user = Join-Path (Join-Path ([Environment]::GetFolderPath('MyDocuments')) '') $studio
    $values = @{ BDSCOMMONDIR = $common; BDSUSERDIR = $user; Platform = 'Win32'; Config = 'Release' }
    if ($BdsRoot) { $values['BDS'] = $BdsRoot; $values['BDSLIB'] = (Join-Path $BdsRoot 'lib') }
    $catalog = Get-DelphiRegistryValue $entry.key 'RootDir' 'CatalogRepository'
    if ($catalog) { $values['BDSCatalogRepository'] = $catalog }
    $ide = Get-DelphiIdeEnvironment $Package
    foreach ($k in @($ide.Keys)) { if (-not $values.ContainsKey($k)) { $values[$k] = $ide[$k] } }
    $expanded = [regex]::Replace($raw, '\$\(([^)]+)\)', {
            param($m)
            $name = $m.Groups[1].Value
            foreach ($k in $values.Keys) { if ($k -ieq $name) { return [string]$values[$k] } }
            # The IDE expands the process environment too ($(APPDATA), $(PUBLIC)).
            $fromEnvironment = [Environment]::GetEnvironmentVariable($name)
            if ($fromEnvironment) { return $fromEnvironment }
            $m.Value
        })
    @($expanded -split ';' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
}

# The file msbuild (after rsvars.bat) reads the IDE's library path from: EnvOptions.proj in the user's roaming
# profile, under the BDS key's own folder (CodeGear\BDS\7.0, Embarcadero\BDS\20.0). The IDE writes it at its first
# start for that user; $null for a package version this script does not know, or when APPDATA is unset.
function Get-DelphiEnvOptionsProj([int]$Package) {
    if (-not $script:DelphiVersions.Contains([string]$Package) -or -not $env:APPDATA) { return $null }
    Join-Path (Join-Path $env:APPDATA $script:DelphiVersions[[string]$Package].key) 'EnvOptions.proj'
}

# The library path msbuild takes from this EnvOptions.proj (raw, macros kept): Win32LibraryPath (Delphi 2010 to XE),
# else DelphiLibraryPath of a group with no condition or one that names Win32 (10.x). $null when the file does not
# parse or holds neither.
function Get-DelphiEnvOptionsLibraryPath([string]$Path) {
    # XmlDocument.Load reads the bytes as the BOM or the encoding declaration says (UTF-8 without either); Get-Content
    # read a BOM-less UTF-8 file as ANSI in Windows PowerShell 5.1, and a non-ASCII folder no longer matched.
    try { $doc = New-Object Xml.XmlDocument; $doc.Load($Path) } catch { return $null }
    if (-not $doc -or -not $doc.DocumentElement) { return $null }
    $win32 = @($doc.SelectNodes("//*[local-name()='Win32LibraryPath']") | ForEach-Object { $_.InnerText })
    if ($win32.Count -gt 0) { return $win32[-1] }
    $delphi = @($doc.SelectNodes("//*[local-name()='DelphiLibraryPath']") | Where-Object {
            $condition = $_.ParentNode.GetAttribute('Condition')
            -not $condition -or $condition -match 'Win32'
        } | ForEach-Object { $_.InnerText })
    if ($delphi.Count -gt 0) { return $delphi[-1] }
    $null
}

# The registry Search Path entries (expanded) that the EnvOptions.proj library path lacks: the IDE wrote the
# file before they were added (by a script, say), so msbuild after rsvars.bat does not search them. Compared without
# case, surrounding double quotes and a trailing `\`, with `/` read as `\` and a doubled `\` as one (a leading UNC `\\`
# kept). Empty when the file does not parse or names no library path (nothing is known to be stale).
function Get-DelphiEnvOptionsMissing([int]$Package, [string]$BdsRoot, [string]$Path) {
    $raw = Get-DelphiEnvOptionsLibraryPath $Path
    if ($null -eq $raw) { return @() }
    $norm = {
        param($e)
        $s = $e.Trim().Trim([char]34).Trim().Replace([char]47, [char]92)
        $unc = if ($s.StartsWith('\\')) { '\\' } else { '' }
        ($unc + ($s.Substring($unc.Length) -replace '\\{2,}', '\')).TrimEnd([char]92).ToLowerInvariant()
    }
    $have = @(Expand-DelphiLibraryPath $Package $BdsRoot $raw | ForEach-Object { & $norm $_ })
    @(Get-DelphiLibrarySearchPath $Package $BdsRoot | Where-Object { $have -notcontains (& $norm $_) })
}

# The public Dcp folder of this version (where installed component libraries put their .dcp files).
function Get-DelphiPublicDcpFolder([int]$Package) {
    if (-not $script:DelphiVersions.Contains([string]$Package)) { return $null }
    $entry = $script:DelphiVersions[[string]$Package]
    $studio = Get-DelphiStudioFolder $Package
    Join-Path (Join-Path (Join-Path $env:PUBLIC 'Documents') $studio) 'Dcp'
}

# The packages with no <name>.dcp in BDS lib or in any of the search folders (the public Dcp folder and the IDE
# library path, which the caller passes). A path to a folder; a folder that is not there holds nothing.
function Find-MissingDelphiPackages([string[]]$Packages, [string]$BdsRoot, [string[]]$SearchPath) {
    $folders = @()
    if ($BdsRoot) { $folders += @((Join-Path $BdsRoot 'lib'), (Join-Path $BdsRoot 'lib\win32\release')) }
    $folders += @($SearchPath | Where-Object { $_ })
    @($Packages | Where-Object { $_ } | Where-Object {
            $name = $_
            -not ($folders | Where-Object { Test-Path -LiteralPath (Join-Path $_ ($name + '.dcp')) -PathType Leaf })
        })
}

# --- code page -----------------------------------------------------------------------------------------------------

# The code page the project says its base configuration builds with (DCC_CodePage, or --codepage: in
# DCC_AdditionalSwitches), else $null. Only the groups a Win32 build of that configuration reads count
# (Get-DelphiConfigChainGroups; $Config empty = the .dproj's default configuration): a code page of Release alone, or
# of Win64 alone, is not the base build's. The last value in file order wins, as MSBuild evaluates it.
function Get-DelphiCodePage($Dproj, [string]$SourceFolder, [string]$Config = '') {
    if (-not $Dproj) { return $null }
    $found = $null
    foreach ($g in @(Get-DelphiConfigChainGroups $Dproj $Config)) {
        foreach ($n in @($g.ChildNodes)) {
            if ($n.LocalName -eq 'DCC_CodePage' -and $n.InnerText.Trim() -match '^\d+$') { $found = [int]$n.InnerText.Trim() }
            elseif ($n.LocalName -eq 'DCC_AdditionalSwitches' -and $n.InnerText -match '(?i)--?codepage[:=](\d+)') { $found = [int]$Matches[1] }
        }
    }
    $found
}

# Whether a .dpr or .pas of the project holds non-ASCII bytes with no Unicode byte order mark (so the compiler reads
# them in the machine's ANSI code page).
function Test-DelphiNonAsciiSource([string]$SourceFolder, [string[]]$Extra = @()) {
    $files = @()
    if ($SourceFolder -and (Test-Path -LiteralPath $SourceFolder -PathType Container)) {
        $files += @(Get-ChildItem -LiteralPath $SourceFolder -File -ErrorAction SilentlyContinue |
                Where-Object { $_.Extension -in @('.dpr', '.pas') } | ForEach-Object { $_.FullName })
    }
    $files += @($Extra)
    foreach ($file in @($files | Select-Object -Unique)) {
        try { $bytes = [IO.File]::ReadAllBytes($file) } catch { continue }
        if ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF) { continue }
        if ($bytes.Length -ge 2 -and (($bytes[0] -eq 0xFF -and $bytes[1] -eq 0xFE) -or ($bytes[0] -eq 0xFE -and $bytes[1] -eq 0xFF))) { continue }
        # Latin-1 maps each byte to the char of the same value, so one regex finds a byte above 127.
        if ([Text.Encoding]::GetEncoding(28591).GetString($bytes) -match '[^\x00-\x7F]') { return $true }
    }
    $false
}

# The .dpr of this project and the unit files it names (Name in 'Sub\Unit.pas'), as full paths.
function Get-DelphiProgramFiles($Dproj, [string]$SourceFolder) {
    if (-not $Dproj -or -not $SourceFolder) { return @() }
    $main = @($Dproj.SelectNodes("//*[local-name()='MainSource']") | ForEach-Object { $_.InnerText.Trim() } | Where-Object { $_ })[0]
    if (-not $main) { return @() }
    $dpr = Join-Path $SourceFolder $main
    if (-not (Test-Path -LiteralPath $dpr -PathType Leaf)) { return @() }
    try { $text = [Text.Encoding]::GetEncoding(28591).GetString([IO.File]::ReadAllBytes($dpr)) } catch { return @() }
    $files = @($dpr)
    foreach ($m in [regex]::Matches($text, "(?i)\bin\s+'([^'\r\n]+\.(?:pas|dpr))'")) {
        try { $files += [IO.Path]::GetFullPath((Join-Path $SourceFolder $m.Groups[1].Value.Replace('/', '\'))) } catch { }
    }
    $files
}

# The toolchain facts of one Delphi candidate. $Dproj is $null for a program built from its .dpr alone. $ProjectRoot
# (default: the source folder) is the tree whose own .dpk packages are never missing.
# missing_packages names only what is surely missing (no false alarm): a static-link build (UsePackages not true for
# Win32) loads no package; a package the tree builds is there; a search path entry that still holds a macro makes
# every "not found" inconclusive, so nothing is listed.
function Get-DelphiToolchain($Dproj, [string]$SourceFolder, [string]$ProjectRoot = '') {
    if (-not $ProjectRoot) { $ProjectRoot = $SourceFolder }
    $v = Get-DelphiVersionFromDproj $Dproj
    $compiler = if ($null -ne $v.package) { Find-DelphiCompiler ([int]$v.package) } else { [pscustomobject]@{ present = $false; root = $null; dcc32 = $null } }
    $missing = @()
    $unresolved = @()
    if ($compiler.present -and (Test-DelphiUsesRuntimePackages $Dproj)) {
        $search = @(Get-DelphiPublicDcpFolder ([int]$v.package)) + @(Get-DelphiLibrarySearchPath ([int]$v.package) $compiler.root)
        $unresolved = @($search | Where-Object { $_ -match '\$\(' })
        $missing = @(Find-MissingDelphiPackages @(Get-DelphiWin32UsePackages $Dproj) $compiler.root $search)
        if ($missing.Count -gt 0) {
            if ($unresolved.Count -gt 0) { $missing = @() }
            else {
                $own = @(Get-DelphiTreePackages $ProjectRoot)
                $missing = @($missing | Where-Object { $own -notcontains $_ })
            }
        }
    }
    $envOptions = if ($null -ne $v.package) { Get-DelphiEnvOptionsProj ([int]$v.package) } else { $null }
    $libraryPath = if ($envOptions) { [bool](Test-Path -LiteralPath $envOptions -PathType Leaf) } else { $null }
    $envMissing = @()
    if ($libraryPath) {
        $envMissing = @(Get-DelphiEnvOptionsMissing ([int]$v.package) $compiler.root $envOptions)
        if ($envMissing.Count -gt 0) { $libraryPath = $false }
    }
    $codePage = Get-DelphiCodePage $Dproj $SourceFolder
    $unknown = ($null -eq $codePage) -and (Test-DelphiNonAsciiSource $SourceFolder @(Get-DelphiProgramFiles $Dproj $SourceFolder))
    [ordered]@{
        delphi            = $v.version
        package           = $v.package
        source            = $v.source
        compiler_present  = [bool]$compiler.present
        dcc32             = $compiler.dcc32
        missing_packages  = $missing
        # Search path entries that still hold a macro after expansion: while there is one, missing_packages is not
        # checked (empty), and the facts say so here instead of staying silent.
        search_path_unresolved = $unresolved
        # Whether msbuild gets the IDE's library path: the IDE's EnvOptions.proj for this user exists (it is written
        # at the IDE's first start) and its library path holds every registry Search Path entry. $null (and
        # no file named) while the Delphi version is unknown.
        msbuild_library_path = $libraryPath
        env_options_proj  = $envOptions
        # The registry Search Path entries the file lacks (a stale file: msbuild_library_path is then false).
        env_options_missing = $envMissing
        code_page         = $codePage
        code_page_unknown = [bool]$unknown
    }
}
