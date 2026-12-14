<#
.SYNOPSIS
  Names each application in a project's source with its technology and the Deskcheck adapter that drives it.
  Exit 0 found; 1 no source; 2 usage.

.DESCRIPTION
  Every project file under -ProjectRoot is read; the folders .git, bin, obj, node_modules, .deskcheck, .venv, venv,
  __pycache__, target, build, .gradle, out, .idea, CMakeFiles, the vendored-code folders external, third_party,
  3rdparty and vendor, a git submodule (a path = entry of the root .gitmodules), a Python virtual env (a folder holding
  pyvenv.cfg), a CMake build folder (one holding CMakeCache.txt and no CMakeLists.txt) and everything below them, a
  folder that cannot be read, and a junction or folder link are skipped; in a folder built in place (CMakeCache.txt
  beside its CMakeLists.txt) the .vcxproj files are CMake's output and are not read. A candidate is
  an application, by its project file; each gets the in-app adapter of its technology, and uia only where that
  adapter cannot go, with a reason:
    .dproj, or a .dpr that is a program and has no .dproj beside it, VCL
                                                        delphi-vcl  over http-loopback
    the same, FMX (a .dproj whose FrameworkType is FMX, or a program that uses an FMX. unit)
                                                        delphi-fmx  over http-loopback
    .csproj with <UseWPF>true (or a PresentationFramework reference)        wpf  over wpf
    .csproj with <UseWindowsForms>true (or a System.Windows.Forms reference) winforms  over winforms
      either of them on .NET Framework (not SDK-style - no Sdk attribute, <Sdk Name> or <Import Sdk> - or a
      net4x-style target framework)                     wpf or winforms  over uia, reason: .NET Framework
      either of them on .NET 7 or earlier (net5.0-net7.0, netcoreapp*)
                                                        wpf or winforms  over uia, reason: .NET 8 or later
      (a multi-targeted project with a .NET 8 or later target among them gets its adapter)
    a CMakeLists.txt with an executable that finds Qt, links a Qt module (Qt6::Widgets, Qt${QT_VERSION_MAJOR}::Widgets)
    or calls qt_add_executable, and names a Qt GUI module (Widgets, Gui, Quick, Qml) or is a WIN32 executable, or a
    .vcxproj that names Qt
                                                        qt  over qt
      a Qt 5 project (Qt5 named and Qt6 never, in the file or, where it finds no Qt itself, in the nearest parent
      CMakeLists.txt that does; a .vcxproj whose QtInstall is a 5.x kit or a ...\5.x install path)
                                                        qt  over uia, reason: Qt 5
      a Qt CMake project that links Qt Quick or Qml and no Widgets
                                                        qt  over uia, reason: Qt Quick (QML)
    .pro (not TEMPLATE = lib or subdirs)                qt  over uia, reason: qmake
    any other .vcxproj, or a CMakeLists.txt without Qt with add_executable(<name> WIN32, WIN32_EXECUTABLE TRUE or
    CMAKE_WIN32_EXECUTABLE ON (CMake comment lines are not read)
                                                        win32  over win32
    a package.json (outside node_modules, not a packaged copy under resources\app) with a main or an index.js
    beside it that names electron in dependencies, or only in devDependencies when its main file opens a
    BrowserWindow, the package is private, or a script starts electron
                                                        electron  over electron
    a pyproject.toml whose [project] dependencies or [tool.poetry.dependencies] name PyQt6 or PySide6 (also
    -Essentials, -Addons, -Qt6; names compared PEP 503 normalized, so pyside6_essentials matches)
                                                        python-qt  over python
    a pyproject.toml whose [project.scripts] or [project.gui-scripts] names a module that imports tkinter
                                                        python-tk  over python
    a pom.xml (packaging not pom) or a build.gradle or build.gradle.kts that names JavaFX (an org.openjfx
    dependency or plugin, the javafxplugin, a javafx { block)
                                                        java-javafx  over java
    a pom.xml or Gradle build without JavaFX whose src/main/java beside it has a .java file
    importing javax.swing. and one declaring static void main(
                                                        java-swing  over java
  The build files are read as text; Maven and Gradle are not run. Each Gradle subproject's build file is its own
  candidate; a folder holding both a pom.xml and a build.gradle gives two.
  No candidate: a .dproj whose AppType is not Application, or whose MainSource is no .dpr program (a package, a
  library); a Delphi program that is a console program, or uses DUnitX, DUnit or TestInsight; a .csproj whose OutputType is not Exe or WinExe, or that references xunit, NUnit
  or MSTest, or is neither WPF nor WinForms; a .vcxproj whose ConfigurationType is not Application, or that uses
  Google Test, Catch2, doctest, Boost.Test or the Microsoft C++ unit test framework; a .pro with QT += testlib or
  CONFIG += testcase; a Qt CMakeLists.txt that links Qt::Test or uses a C++ test framework, or whose executable is
  a console one linking no Qt GUI module (a tool on Qt6::Core); a CMakeLists.txt without Qt that has no WIN32
  executable, or uses one of the C++ test frameworks above; a package.json without electron or without a main or
  index.js, or one that does not parse; a pyproject.toml with
  neither a Qt binding requirement nor a script module that imports tkinter (a library, a command-line tool, a
  test-only project that names pytest); a pom.xml with packaging pom; a Java build that names no JavaFX and has no
  Swing import or no main in src/main/java (a library, a Swing import only in src/test/java); a settings.gradle alone.

  Prints one JSON object (schema deskcheck.project-facts/3):
    {"schema", "status": "found"|"no_source", "candidates": [{"project": <path relative to the root>, "technology", "adapter",
     "reason": <why uia, only when adapter is uia>,
     "toolchain": <Delphi only> {"delphi": <'2010', 'XE' ... '13' or 'unknown'>, "package": <140 ... 370 or null>,
       "source": "packages"|"ProjectVersion"|"none", "compiler_present", "dcc32": <path or null>,
       "missing_packages": [<component packages whose .dcp the compiler cannot find; empty while the compiler is
       absent, for a static-link build (UsePackages not true for Win32), for a package whose .dpk is in the project,
       and while a library path entry holds a macro this script cannot expand>],
       "search_path_unresolved": [<library path entries that still hold such a macro: the package check was not made>],
       "msbuild_library_path": <true when the IDE's EnvOptions.proj of this user exists, so msbuild after rsvars.bat gets
       the IDE's library path; false when the IDE never started on this profile, or when the file is stale (it lacks
       registry Search Path entries); null while the Delphi is unknown>,
       "env_options_proj": <that file's path, or null>,
       "env_options_missing": [<the registry Search Path entries, expanded, that the file's library path lacks>],
       "code_page": <DCC_CodePage or --codepage of the Win32 groups of the .dproj's default configuration (Base, its
       Cfg_N and their Win32 groups; not Release-only or Win64-only), or null>,
       "code_page_unknown": <non-ASCII sources and no code page>},
     "why": <short phrase: why this candidate is where it is in the order>}],
     "deskcheck_toml_branches": [<the local and remote-tracking branches, the current one left out (its upstream kept), whose tree holds
       the project's deskcheck.toml (the -ProjectRoot folder's, relative to the repository's top): Deskcheck work on
       another branch; empty outside a git repository>]}
  The adapter is the runner's [app] adapter value, as deskcheck init --adapter takes it.
  Candidates are sorted: one that a .groupproj lists or whose output exe exists first, a demo or test name
  (Project1, or Demo, Test, Sample as a word or a CamelCase part: AppDemo, MyApp.Tests) last, then by path.
  No candidate is no source (setup.no_source): Deskcheck tests an application whose
  source is here; a folder with only an exe is refused.

  Exit codes: 0 found; 1 no source (the JSON on stdout, the envelope {"code", "message", "details"} on stderr);
  2 a usage error.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Get-DeskcheckProjectFacts.ps1 -ProjectRoot C:\work\my-app
#>
param(
    # The developer's project root.
    [string]$ProjectRoot = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
. (Join-Path $PSScriptRoot 'lib\SetupCommon.ps1')
. (Join-Path $PSScriptRoot 'lib\DelphiToolchain.ps1')

$SkipFolders = @('.git', 'bin', 'obj', 'node_modules', '.deskcheck', '.venv', 'venv', '__pycache__',
    'target', 'build', '.gradle', 'out', '.idea', 'CMakeFiles', 'external', 'third_party', '3rdparty', 'vendor')
# The full paths of the git submodules (.gitmodules path = entries at the project root): vendored code, not own source.
$SubmodulePaths = @()
$TestFrameworks = '^(xunit|xunit\..+|NUnit|NUnit\..+|MSTest|MSTest\..+)$'
$CppTestFrameworks = '(?i)\b(gtest|gmock|googletest|catch2|doctest|boost[._]?unit_test|CppUnitTest)'
$ReasonNetFramework = 'a .NET Framework project: the in-app adapters need .NET 8 or later'
$ReasonOldNet = 'a project on .NET 7 or earlier: the in-app adapters need .NET 8 or later'
$ReasonQmake = 'a qmake project: the Qt adapter builds with CMake'
$ReasonQml = 'a Qt Quick (QML) application: the Qt adapter reads Qt Widgets'
$ReasonQt5 = 'a Qt 5 application: the Qt adapter needs Qt 6'

# Every file under $Dir, the skipped folders left out (Get-ChildItem -Recurse cannot prune them). A folder that
# cannot be read is skipped, and a junction or folder link is never followed: it may lead back up the tree.
# -InSource: $Dir is a Java source root, where out, build and target are package names, not build output.
function Get-SourceFiles([string]$Dir, [switch]$InSource) {
    try { $items = @(Get-ChildItem -LiteralPath $Dir -Force -ErrorAction Stop) } catch { return }
    foreach ($item in $items) {
        if ($item.PSIsContainer) {
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
            # A Python virtual env (whatever its name) holds installed packages, not the project's source.
            if (Test-Path -LiteralPath (Join-Path $item.FullName 'pyvenv.cfg') -PathType Leaf) { continue }
            # A CMake build folder (whatever its name) holds generated projects, not the project's source. A source
            # folder built in place has its CMakeLists.txt beside the cache and stays.
            if (-not $InSource -and (Test-Path -LiteralPath (Join-Path $item.FullName 'CMakeCache.txt') -PathType Leaf) -and
                -not (Test-Path -LiteralPath (Join-Path $item.FullName 'CMakeLists.txt') -PathType Leaf)) { continue }
            if ($SubmodulePaths -contains $item.FullName) { continue }
            if ($InSource -or $SkipFolders -notcontains $item.Name) { Get-SourceFiles $item.FullName -InSource:$InSource }
        }
        else { $item }
    }
}

function Read-Xml([string]$Path) {
    try { [xml][IO.File]::ReadAllText($Path) } catch { $null }
}

# The text of every element with this local name (MSBuild files may or may not carry the msbuild namespace).
function Get-Values($Xml, [string]$Name) {
    @($Xml.SelectNodes("//*[local-name()='$Name']") | ForEach-Object { $_.InnerText.Trim() })
}

function Get-Includes($Xml, [string]$Item) {
    @($Xml.SelectNodes("//*[local-name()='$Item']") | ForEach-Object { $_.GetAttribute('Include') } | Where-Object { $_ })
}

function Get-CsprojFacts([string]$Path) {
    $xml = Read-Xml $Path
    if (-not $xml) { return $null }
    $output = @(Get-Values $xml 'OutputType')
    if (-not ($output | Where-Object { $_ -eq 'Exe' -or $_ -eq 'WinExe' })) { return $null }
    $packages = @(Get-Includes $xml 'PackageReference')
    if ($packages | Where-Object { $_ -match $TestFrameworks }) { return $null }
    $references = @(Get-Includes $xml 'Reference' | ForEach-Object { ($_ -split ',')[0].Trim() })
    if ((Get-Values $xml 'IsTestProject') -contains 'true') { return $null }
    # SDK-style: an Sdk attribute on <Project>, an <Sdk Name=...> element, or an <Import Sdk=...>. An old-style project
    # is .NET Framework.
    $sdkElements = @($xml.SelectNodes("//*[local-name()='Sdk']") | Where-Object { $_.GetAttribute('Name') })
    $sdkImports = @($xml.SelectNodes("//*[local-name()='Import']") | Where-Object { $_.GetAttribute('Sdk') })
    $sdk = ($xml.DocumentElement.GetAttribute('Sdk') -ne '') -or ($sdkElements.Count -gt 0) -or ($sdkImports.Count -gt 0)
    $frameworks = @(@(Get-Values $xml 'TargetFramework') + @(Get-Values $xml 'TargetFrameworks') | ForEach-Object { $_ -split ';' } |
            ForEach-Object { $_.Trim() } | Where-Object { $_ })
    # A target framework below .NET 8: net4x/net3x/net2x (.NET Framework, no dot), netcoreappN, or net5.0-net7.0. A
    # multi-targeted project with a .NET 8 or later target gets the adapter (the recipe wires that target only).
    $modern = [bool]($frameworks | Where-Object { $_ -match '^net(\d+)\.\d' -and [int]$Matches[1] -ge 8 })
    $netFramework = (-not $sdk) -or ((-not $modern) -and [bool]($frameworks | Where-Object { $_ -match '^net\d+$' }))
    $oldNet = (-not $modern) -and [bool]($frameworks | Where-Object { $_ -match '^netcoreapp' -or ($_ -match '^net(\d+)\.\d' -and [int]$Matches[1] -lt 8) })
    $tech = $null
    if ((Get-Values $xml 'UseWPF') -contains 'true' -or $references -contains 'PresentationFramework') { $tech = 'wpf' }
    elseif ((Get-Values $xml 'UseWindowsForms') -contains 'true' -or $references -contains 'System.Windows.Forms') { $tech = 'winforms' }
    if (-not $tech) { return $null }
    if ($netFramework) { return @($tech, 'uia', $ReasonNetFramework) }
    if ($oldNet) { return @($tech, 'uia', $ReasonOldNet) }
    @($tech, $tech)
}

function Get-VcxprojFacts([string]$Path) {
    $xml = Read-Xml $Path
    if (-not $xml) { return $null }
    if ((Get-Values $xml 'ConfigurationType') -notcontains 'Application') { return $null }
    $text = [IO.File]::ReadAllText($Path)
    # A test program: Google Test, Catch2, doctest, Boost.Test or the Microsoft C++ unit test framework.
    if ($text -match $CppTestFrameworks) { return $null }
    if ($text -cmatch '\bQt') {
        # Qt VS Tools: the kit is named in <QtInstall> (5.15.2_msvc2019_64, a kit name such as Qt5.15, or an install
        # path such as C:\Qt\5.15.2\msvc2019_64).
        $install = @(Get-Values $xml 'QtInstall') -join ' '
        $qt5 = ($install -match '(^|\s|Qt|[\\/])5\.') -or ((-not $install) -and $text -cmatch '\bQt5' -and $text -cnotmatch '\bQt6')
        if ($qt5) { return @('qt', 'uia', $ReasonQt5) }
        return @('qt', 'qt')
    }
    @('win32', 'win32')
}

function Get-ProFacts([string]$Path) {
    $text = [IO.File]::ReadAllText($Path)
    if ($text -match '(?m)^\s*TEMPLATE\s*=\s*(lib|subdirs)\b') { return $null }
    # A Qt Test program.
    if ($text -match '(?m)^\s*(QT\s*\+?=.*\btestlib\b|CONFIG\s*\+?=.*\btestcase\b)') { return $null }
    @('qt', 'uia', $ReasonQmake)
}

# Whether a CMake file that names a C++ test framework or Qt Test still builds an application: one executable target
# (add_executable or qt_add_executable, not IMPORTED or ALIAS) that is no test program. A test program is named like
# one (test, tests, unit_tests, app_test, test_app), links a test framework or Qt Test, or is registered with
# add_test, gtest_discover_tests, catch_discover_tests or doctest_discover_tests.
function Test-CMakeAppTarget([string]$Text) {
    foreach ($m in [regex]::Matches($Text, '(?i)\b(?:qt\d?_)?add_executable\s*\(\s*([\w.${}-]+)([^)]*)\)')) {
        if ($m.Groups[2].Value -match '(?i)\b(IMPORTED|ALIAS)\b') { continue }
        $target = $m.Groups[1].Value
        if ($target -match '(?i)(^|[_.-])(unit_?)?tests?$|^tests?([_.-]|$)') { continue }
        $name = [regex]::Escape($target)
        $links = @([regex]::Matches($Text, '(?i)\btarget_link_libraries\s*\(\s*' + $name + '(?![\w.-])([^)]*)\)') |
                ForEach-Object { $_.Groups[1].Value }) -join ' '
        if ($links -match $CppTestFrameworks -or $links -match '(?i)\bQt\d?::Test\b') { continue }
        if ($Text -match ('(?i)\b(add_test|gtest_discover_tests|gtest_add_tests|catch_discover_tests|doctest_discover_tests)\s*\(\s*(NAME\s+\S+\s+COMMAND\s+)?' + $name + '(?![\w.-])')) { continue }
        return $true
    }
    $false
}

# A Qt project that builds an executable and links no Qt Test (a Qt Quick one that names no Widgets stays on uia), or
# a project without Qt whose executable is a WIN32 (GUI) one and that uses no C++ test framework. A library alone
# is no application.
function Get-CMakeFacts([string]$Path) {
    # Comment lines go first: a commented-out add_executable or find_package counts for nothing.
    $text = [regex]::Replace([IO.File]::ReadAllText($Path), '(?m)^[ \t]*#.*$', '')
    # Qt: the file finds Qt, or (a sub-folder of a Qt project) links a Qt module or calls qt_add_executable.
    # Qt Creator's template links Qt${QT_VERSION_MAJOR}::Widgets.
    $qt = ($text -match '(?i)find_package\s*\(\s*Qt') -or ($text -cmatch '\bQt(\d|\$\{[^}]+\})?::\w') -or
        ($text -match '(?i)\bqt\d?_add_executable\s*\(')
    if (-not $qt) {
        # WIN32_EXECUTABLE on the target, or CMAKE_WIN32_EXECUTABLE for every target.
        $win32 = ($text -match '(?i)\badd_executable\s*\(\s*[\w.${}-]+\s+WIN32\b') -or
            (($text -match '(?i)\badd_executable\s*\(') -and ($text -match '(?i)(\b|\bCMAKE_)WIN32_EXECUTABLE\s+"?(TRUE|ON|YES|1)\b'))
        if (-not $win32) { return $null }
        if ($text -match $CppTestFrameworks -and -not (Test-CMakeAppTarget $text)) { return $null }
        return @('win32', 'win32')
    }
    if ($text -notmatch '(?i)\b(qt\d?_)?add_executable\s*\(') { return $null }
    if (($text -match '(?i)\bQt\d?::Test\b' -or $text -match $CppTestFrameworks) -and -not (Test-CMakeAppTarget $text)) { return $null }
    # A GUI executable: it names a Qt GUI module (Widgets, Gui, Quick, Qml; Qt5Widgets in the old per-module style) or
    # is a WIN32 one. A console tool that links Qt Core alone is no application.
    $gui = ($text -cmatch '(\b|Qt\d)(Widgets|Gui|Quick|Qml)\b') -or
        ($text -match '(?i)\b(qt\d?_)?add_executable\s*\(\s*[\w.${}-]+\s+WIN32\b') -or
        ($text -match '(?i)(\b|\bCMAKE_)WIN32_EXECUTABLE\s+"?(TRUE|ON|YES|1)\b')
    if (-not $gui) { return $null }
    # Qt 5: the adapter builds against Qt 6 only. Qt5 named and Qt6 never (find_package(QT NAMES Qt6 Qt5) finds Qt 6
    # first). A sub-folder file that names no Qt major itself (only Qt${QT_VERSION_MAJOR} or Qt::) takes the version
    # from the nearest CMakeLists.txt above it, up to the project root, that finds Qt 5 or Qt 6 by name.
    $versionText = $text
    if ($text -cnotmatch '\bQt[56]') {
        $dir = Split-Path -Parent (Split-Path -Parent $Path)
        while ($dir -and $dir.Length -ge $ProjectRoot.Length) {
            $parent = Join-Path $dir 'CMakeLists.txt'
            if (Test-Path -LiteralPath $parent -PathType Leaf) {
                try { $parentText = [regex]::Replace([IO.File]::ReadAllText($parent), '(?m)^[ \t]*#.*$', '') } catch { $parentText = '' }
                if ($parentText -match '(?i)find_package\s*\(\s*Qt' -and $parentText -cmatch '\bQt[56]') { $versionText = $text + "`n" + $parentText; break }
            }
            $dir = Split-Path -Parent $dir
        }
    }
    if ($versionText -cmatch '\bQt5' -and $versionText -cnotmatch '\bQt6') { return @('qt', 'uia', $ReasonQt5) }
    # Qt module names are case-sensitive: Quick or Qml with no Widgets is a Qt Quick application.
    if ($text -cmatch '(\b|Qt\d)(Quick|Qml)\b' -and $text -cnotmatch '(\b|Qt\d)Widgets\b') { return @('qt', 'uia', $ReasonQml) }
    @('qt', 'qt')
}

# Whether a package.json folder is a member of an npm, Yarn or pnpm workspace: a folder above it, up to the project
# root, holds a package.json with workspaces or a pnpm-workspace.yaml.
function Test-WorkspaceMember($Folder) {
    $dir = $Folder.Parent
    while ($dir -and $dir.FullName.Length -ge $ProjectRoot.Length) {
        if (Test-Path -LiteralPath (Join-Path $dir.FullName 'pnpm-workspace.yaml') -PathType Leaf) { return $true }
        $json = Join-Path $dir.FullName 'package.json'
        if (Test-Path -LiteralPath $json -PathType Leaf) {
            try { $root = [IO.File]::ReadAllText($json) | ConvertFrom-Json } catch { $root = $null }
            if ($root -and $root.PSObject.Properties['workspaces']) { return $true }
        }
        $dir = $dir.Parent
    }
    $false
}

# An Electron application: a package.json that names electron in dependencies or devDependencies and has a main
# (the main process the adapter starts in). node_modules is skipped by the walk; a file that does not parse is none.
function Get-PackageJsonFacts($File) {
    # A packaged copy of an app (resources\app of a built or electron-builder output) is no second application.
    $folder = $File.Directory
    if ($folder.Name -eq 'app' -and $folder.Parent -and $folder.Parent.Name -eq 'resources') { return $null }
    try { $doc = [IO.File]::ReadAllText($File.FullName) | ConvertFrom-Json } catch { return $null }
    if (-not $doc) { return $null }
    # No main: Electron starts index.js beside the package.json.
    $main = if ($doc.PSObject.Properties['main'] -and [string]$doc.main) { [string]$doc.main } else { $null }
    $indexJs = Join-Path $folder.FullName 'index.js'
    if (-not $main -and -not (Test-Path -LiteralPath $indexJs -PathType Leaf)) { return $null }
    $inDeps = $doc.PSObject.Properties['dependencies'] -and $doc.dependencies -and $doc.dependencies.PSObject.Properties['electron']
    $inDev = $doc.PSObject.Properties['devDependencies'] -and $doc.devDependencies -and $doc.devDependencies.PSObject.Properties['electron']
    if (-not ($inDeps -or $inDev)) { return $null }
    if ($inDeps) { return @('electron', 'electron') }
    # electron only in devDependencies: an npm library tests against it that way too. An application's main process
    # opens a BrowserWindow; a main that opens none itself (it requires a window module) or is not built yet counts
    # when a script starts electron (electron ., forge, builder, electron-vite) or the package is private (never
    # published) and no workspace member (a workspace's private packages are its libraries too).
    $mainFile = if ($main) { Join-Path $folder.FullName $main } else { $indexJs }
    if ((Test-Path -LiteralPath $mainFile -PathType Leaf)) {
        try { $code = [IO.File]::ReadAllText($mainFile) } catch { $code = '' }
        if ($code -match '\bBrowserWindow\b') { return @('electron', 'electron') }
    }
    if ($doc.PSObject.Properties['private'] -and $doc.private -eq $true -and -not (Test-WorkspaceMember $folder)) { return @('electron', 'electron') }
    if ($doc.PSObject.Properties['scripts'] -and $doc.scripts) {
        foreach ($p in $doc.scripts.PSObject.Properties) {
            if ([string]$p.Value -match '(^|[\s&;|(])(electron|electron-forge|electron-builder|electron-vite)(\s|$)') { return @('electron', 'electron') }
        }
    }
    $null
}

# The Qt 6 binding distributions, by their PEP 503 normalized names (lower case, each run of - _ . one -).
$QtBindings = @('pyqt6', 'pyqt6-qt6', 'pyside6', 'pyside6-essentials', 'pyside6-addons')

function Test-QtBinding([string]$Requirement) {
    if ($Requirement -notmatch '^\s*([A-Za-z0-9][A-Za-z0-9._-]*)') { return $false }
    $QtBindings -contains ($Matches[1].ToLowerInvariant() -replace '[-_.]+', '-')
}

# A Python GUI application, by its pyproject.toml: a Qt 6 binding (PyQt6 or PySide6) named as a requirement of the
# application itself - in [project] dependencies or as a key of [tool.poetry.dependencies]; an optional extra, a
# dependency group or a test plugin such as pytest-qt does not count - else a module named in [project.scripts] or
# [project.gui-scripts] that imports tkinter. A library, a command-line tool or a test-only project is no candidate.
function Remove-TomlComment([string]$Line) {
    # Cut the line at the first '#' that is outside a quoted string; strings do not span lines here.
    $quote = [char]0
    for ($i = 0; $i -lt $Line.Length; $i++) {
        $c = $Line[$i]
        if ($quote -ne [char]0) {
            if ($c -eq '\' -and $quote -eq '"') { $i++ } elseif ($c -eq $quote) { $quote = [char]0 }
        } elseif ($c -eq '"' -or $c -eq "'") { $quote = $c }
        elseif ($c -eq '#') { return $Line.Substring(0, $i) }
    }
    $Line
}

function Get-PyprojectFacts($File) {
    try { $text = [IO.File]::ReadAllText($File.FullName) } catch { return $null }
    $lines = @(@($text -split "`r?`n") | ForEach-Object { Remove-TomlComment $_ })
    $section = ''
    $inDeps = $false
    foreach ($line in $lines) {
        if ($inDeps) {
            # One line of the [project] dependencies array: its quoted requirements, and the closing bracket.
            foreach ($m in [regex]::Matches($line, '"([^"]*)"|''([^'']*)''')) {
                if (Test-QtBinding ($m.Groups[1].Value + $m.Groups[2].Value)) { return @('python-qt', 'python') }
            }
            if (($line -replace '"[^"]*"|''[^'']*''', '') -match '\]') { $inDeps = $false }
            continue
        }
        if ($line -match '^\s*\[([^\[\]]*)\]\s*(#.*)?$') { $section = $Matches[1].Trim(); continue }
        if ($section -eq 'project' -and $line -match '^\s*dependencies\s*=\s*\[(.*)$') {
            $inDeps = $true
            $rest = $Matches[1]
            foreach ($m in [regex]::Matches($rest, '"([^"]*)"|''([^'']*)''')) {
                if (Test-QtBinding ($m.Groups[1].Value + $m.Groups[2].Value)) { return @('python-qt', 'python') }
            }
            if (($rest -replace '"[^"]*"|''[^'']*''', '') -match '\]') { $inDeps = $false }
            continue
        }
        if ($section -eq 'tool.poetry.dependencies' -and $line -match '^\s*["'']?([A-Za-z0-9][A-Za-z0-9._-]*)["'']?\s*=') {
            # A Poetry extra (optional = true) is not a requirement of the application itself.
            if ((Test-QtBinding $Matches[1]) -and $line -notmatch '\boptional\s*=\s*true\b') { return @('python-qt', 'python') }
        }
    }
    $dir = Split-Path -Parent $File.FullName
    $inScripts = $false
    foreach ($line in $lines) {
        if ($line -match '^\s*\[(.*?)\]\s*(#.*)?$') { $inScripts = $Matches[1].Trim() -in @('project.scripts', 'project.gui-scripts'); continue }
        if (-not $inScripts -or $line -notmatch '^\s*[^=#]+=\s*["'']([\w.]+)(:[^"'']*)?["'']') { continue }
        $rel = $Matches[1].Replace('.', '\')
        foreach ($base in @($dir, (Join-Path $dir 'src'))) {
            foreach ($candidate in @((Join-Path $base "$rel.py"), (Join-Path (Join-Path $base $rel) '__init__.py'))) {
                if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) { continue }
                try { $source = [IO.File]::ReadAllText($candidate) } catch { continue }
                if ($source -match '(?m)^\s*(import\s+tkinter\b|from\s+tkinter\b)') { return @('python-tk', 'python') }
            }
        }
    }
    $null
}

# Whether the Gradle version catalog above this build file (gradle/libs.versions.toml, in its folder or any folder up
# to the project root) names org.openjfx under an alias that the build file uses as libs.<alias>.
# Only one-line `alias = { ... }` entries are read: a multi-line catalog table and libs.bundles.* are not detected.
function Test-CatalogJavaFx($File, [string]$BuildText) {
    $dir = Split-Path -Parent $File.FullName
    while ($dir -and $dir.Length -ge $ProjectRoot.Length) {
        $catalog = Join-Path $dir 'gradle\libs.versions.toml'
        if (Test-Path -LiteralPath $catalog -PathType Leaf) {
            try { $lines = @(Get-Content -LiteralPath $catalog -ErrorAction Stop) } catch { $lines = @() }
            foreach ($line in $lines) {
                if ($line -notmatch '^\s*([A-Za-z0-9_.-]+)\s*=.*org\.openjfx') { continue }
                $alias = [regex]::Escape(($Matches[1] -replace '[-_]', '.'))
                if ($BuildText -match "\blibs\.(plugins\.|bundles\.)?$alias(?![\w.-])") { return $true }
            }
        }
        $dir = Split-Path -Parent $dir
    }
    $false
}

# A Java desktop application, by its Maven or Gradle build file read as text: JavaFX named in it (org.openjfx as a
# dependency or plugin, the javafxplugin, a javafx { block, a version catalog alias of org.openjfx, a
# module-info.java requiring a javafx module) is java-javafx; else, with a .java file in src/main/java beside it
# that imports javax.swing. and one that declares static void main(, java-swing. A pom.xml with packaging pom
# aggregates modules and is no application; a library has neither JavaFX nor a main. Each build file is its own
# candidate, so a folder with both a pom.xml and a build.gradle gives two (kept on purpose: either may be the one
# the developer builds with).
function Get-JavaFacts($File) {
    try { $text = [IO.File]::ReadAllText($File.FullName) } catch { return $null }
    if ($File.Name -eq 'pom.xml') {
        $text = [regex]::Replace($text, '(?s)<!--.*?-->', '')
        if ($text -match '<packaging>\s*pom\s*</packaging>') { return $null }
        $javafx = $text -match '<groupId>\s*org\.openjfx\s*</groupId>'
    }
    else {
        # Comments go; a quoted string stays whole, so a '/*' or '//' inside one (a '**/*.xml' glob, a URL) starts none.
        $text = [regex]::Replace($text, '(?s)''(?:[^''\\\r\n]|\\.)*''|"(?:[^"\\\r\n]|\\.)*"|/\*.*?\*/|//[^\r\n]*', {
                param($m) if ($m.Value[0] -eq '/') { ' ' } else { $m.Value } })
        $javafx = ($text -match 'org\.openjfx\.javafxplugin|(?m)^\s*javafx\s*\{|org\.openjfx:javafx-') -or
        (Test-CatalogJavaFx $File $text)
    }
    if ($javafx) { return @('java-javafx', 'java') }
    $source = Join-Path (Split-Path -Parent $File.FullName) 'src\main\java'
    # A module descriptor that requires a JavaFX module.
    $descriptor = Join-Path $source 'module-info.java'
    if (Test-Path -LiteralPath $descriptor -PathType Leaf) {
        try { $module = [IO.File]::ReadAllText($descriptor) } catch { $module = '' }
        $module = [regex]::Replace($module, '(?s)/\*.*?\*/|//[^\r\n]*', ' ')
        if ($module -match '\brequires\s+(?:(?:transitive|static)\s+)*javafx\.\w+') { return @('java-javafx', 'java') }
    }
    $swing = $false
    $main = $false
    foreach ($java in @(Get-SourceFiles $source -InSource | Where-Object { $_.Extension -eq '.java' })) {
        try { $code = [IO.File]::ReadAllText($java.FullName) } catch { continue }
        if ($code -match '(?m)^\s*import\s+(static\s+)?javax\.swing\.') { $swing = $true }
        if ($code -match 'static\s+void\s+main\s*\(') { $main = $true }
        if ($swing -and $main) { break }
    }
    if ($swing -and $main) { return @('java-swing', 'java') }
    $null
}

# A Delphi GUI program that is no test runner: `program` (not library or package), not a console program, and using
# no DUnitX, DUnit or TestInsight unit. Its framework: 'fmx' when it uses an FMX. unit, else 'vcl'; no program: $null.
function Get-DelphiProgramKind([string]$Path) {
    $text = [IO.File]::ReadAllText($Path)
    if ($text -notmatch '(?im)^\s*program\s+\w') { return $null }
    if ($text -match '(?i)\{\$APPTYPE\s+CONSOLE\}') { return $null }
    if ($text -match '(?i)\b(DUnitX\.|TestFramework|GUITestRunner|TextTestRunner|TestInsight\.)') { return $null }
    if ($text -match '(?i)\bFMX\.') { return 'fmx' }
    'vcl'
}

function Get-DelphiFacts([string]$Kind) {
    if ($Kind -eq 'fmx') { return @('delphi-fmx', 'http-loopback') }
    @('delphi-vcl', 'http-loopback')
}

function Get-DprFacts($File) {
    # A program built from its .dpr alone (dcc32 on the command line); one with a .dproj is listed by the .dproj.
    if (Test-Path -LiteralPath ([IO.Path]::ChangeExtension($File.FullName, '.dproj')) -PathType Leaf) { return $null }
    $kind = Get-DelphiProgramKind $File.FullName
    if (-not $kind) { return $null }
    Get-DelphiFacts $kind
}

function Get-DprojFacts($File) {
    # An application: its AppType (where set) is Application, and its MainSource is a .dpr that is a program. FMX by
    # its FrameworkType, else by the units the .dpr uses.
    $xml = Read-Xml $File.FullName
    if (-not $xml) { return $null }
    $appType = @(Get-Values $xml 'AppType')
    if ($appType.Count -gt 0 -and $appType -notcontains 'Application') { return $null }
    $main = @(Get-Values $xml 'MainSource' | Where-Object { $_ })[0]
    if (-not $main -or $main -notmatch '\.dpr$') { return $null }
    $kind = if ((Get-Values $xml 'FrameworkType') -contains 'FMX') { 'fmx' } else { 'vcl' }
    $dpr = Join-Path (Split-Path -Parent $File.FullName) $main
    if (Test-Path -LiteralPath $dpr -PathType Leaf) {
        $fromDpr = Get-DelphiProgramKind $dpr
        if (-not $fromDpr) { return $null }
        if ($fromDpr -eq 'fmx') { $kind = 'fmx' }
    }
    Get-DelphiFacts $kind
}

function Get-Facts($File) {
    if ($File.Name -eq 'CMakeLists.txt') { return Get-CMakeFacts $File.FullName }
    if ($File.Name -eq 'pyproject.toml') { return Get-PyprojectFacts $File }
    if ($File.Name -in @('pom.xml', 'build.gradle', 'build.gradle.kts')) { return Get-JavaFacts $File }
    if ($File.Name -eq 'package.json') { return Get-PackageJsonFacts $File }
    switch ($File.Extension.ToLowerInvariant()) {
        '.dproj' { return Get-DprojFacts $File }
        '.dpr' { return Get-DprFacts $File }
        '.csproj' { return Get-CsprojFacts $File.FullName }
        '.vcxproj' {
            # A tree built in place (CMakeCache.txt in this folder or one above it, up to the project root): a .vcxproj
            # beside a CMakeLists.txt is CMake's output.
            if (Test-Path -LiteralPath (Join-Path $File.DirectoryName 'CMakeLists.txt') -PathType Leaf) {
                $dir = $File.DirectoryName
                while ($dir -and $dir.Length -ge $ProjectRoot.Length) {
                    if (Test-Path -LiteralPath (Join-Path $dir 'CMakeCache.txt') -PathType Leaf) { return $null }
                    $dir = Split-Path -Parent $dir
                }
            }
            return Get-VcxprojFacts $File.FullName
        }
        '.pro' { return Get-ProFacts $File.FullName }
    }
    $null
}

# --- usage --------------------------------------------------------------------------------------------------
if ($args.Count -gt 0) { Exit-Usage "unknown parameter or argument: $($args -join ' ')" }
if (-not $ProjectRoot) { Exit-Usage '-ProjectRoot is missing: the project whose source is read' }
if (-not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) { Exit-Usage "-ProjectRoot is not a folder: $ProjectRoot" }
$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).ProviderPath.TrimEnd('\')
$gitmodules = Join-Path $ProjectRoot '.gitmodules'
if (Test-Path -LiteralPath $gitmodules -PathType Leaf) {
    try { $moduleLines = @([IO.File]::ReadAllLines($gitmodules)) } catch { $moduleLines = @() }
    $SubmodulePaths = @(foreach ($line in $moduleLines) {
            if ($line -match '^\s*path\s*=\s*(.+?)\s*$') { [IO.Path]::GetFullPath((Join-Path $ProjectRoot ($Matches[1].Trim('"').Replace('/', '\').TrimEnd('\')))).TrimEnd('\') }
        })
}

$candidates = New-Object System.Collections.Generic.List[object]
$sourceFiles = @(Get-SourceFiles $ProjectRoot)
# Project full path (lower case) -> the .groupproj that lists it.
$groupOf = @{}
foreach ($g in @($sourceFiles | Where-Object { $_.Extension -eq '.groupproj' })) {
    $gx = Read-Xml $g.FullName
    if (-not $gx) { continue }
    foreach ($inc in @(Get-Includes $gx 'Projects')) {
        $full = [IO.Path]::GetFullPath((Join-Path $g.DirectoryName $inc.Replace('/', '\'))).ToLowerInvariant()
        if (-not $groupOf.ContainsKey($full)) { $groupOf[$full] = $g.Name }
    }
}

# Whether a project name is a demo or test name: Project<N>, or Demo, Test(s), Sample(s) as a whole word or a
# CamelCase part (AppDemo, MyApp.Tests, Sample_X; not LatestPrices, Contest or Attestation).
function Test-DemoName([string]$Name) {
    if ($Name -match '(?i)^Project\d+$') { return $true }
    # An all-caps word is one only where it ends: no letter after it, or a CamelCase part (DEMOApp), so TESTER and
    # DEMOSTAND are not demo names.
    $Name -cmatch '(?<![A-Za-z])(?:[Dd]emos?|[Tt]ests?|[Ss]amples?)(?![a-z])|(?<![A-Za-z])(?:DEMOS?|TESTS?|SAMPLES?)(?=$|[^A-Za-z]|[A-Z][a-z])|(?<=[a-z0-9])(?:Demos?|Tests?|Samples?)(?![a-z])'
}

# Whether the exe a Delphi project builds already exists: beside the project or in its DCC_ExeOutput folder.
function Test-DelphiExeExists($File, $Xml) {
    $dir = $File.DirectoryName
    $main = if ($Xml) { @(Get-Values $Xml 'MainSource' | Where-Object { $_ })[0] } else { $null }
    $name = if ($main) { [IO.Path]::GetFileNameWithoutExtension($main) } else { [IO.Path]::GetFileNameWithoutExtension($File.Name) }
    $folders = @($dir)
    if ($Xml) {
        foreach ($o in @(Get-Values $Xml 'DCC_ExeOutput' | Where-Object { $_ })) {
            foreach ($platform in @('Win32', 'Win64')) {
                foreach ($config in @('Debug', 'Release')) {
                    $out = ($o -replace '(?i)\$\(Platform\)', $platform) -replace '(?i)\$\(Config\)', $config
                    # An absolute DCC_ExeOutput is where the exe goes; only a relative one is under the project.
                    $folders += $(if ([IO.Path]::IsPathRooted($out)) { $out } else { Join-Path $dir $out })
                }
            }
        }
    }
    foreach ($folder in $folders) {
        if (Test-Path -LiteralPath (Join-Path $folder ($name + '.exe')) -PathType Leaf) { return $true }
    }
    $false
}

foreach ($f in $sourceFiles) {
    $facts = Get-Facts $f
    if (-not $facts) { continue }
    $candidate = [ordered]@{ project = $f.FullName.Substring($ProjectRoot.Length + 1); technology = $facts[0]; adapter = $facts[1] }
    if (@($facts).Count -gt 2 -and $facts[2]) { $candidate['reason'] = $facts[2] }
    $listedIn = $groupOf[$f.FullName.ToLowerInvariant()]
    $exeExists = $false
    if ($facts[0] -like 'delphi-*') {
        $xml = if ($f.Extension -eq '.dproj') { Read-Xml $f.FullName } else { $null }
        $candidate['toolchain'] = Get-DelphiToolchain $xml $f.DirectoryName $ProjectRoot
        $exeExists = Test-DelphiExeExists $f $xml
    }
    $demo = Test-DemoName ([IO.Path]::GetFileNameWithoutExtension($f.Name))
    $why = @()
    if ($listedIn) { $why += "listed in $listedIn" }
    if ($exeExists) { $why += 'output exe exists' }
    if ($demo) { $why += 'demo or test name' }
    elseif ($why.Count -eq 0) { $why += 'not a demo or test name' }
    $candidate['why'] = $why -join '; '
    $candidate['_demo'] = [bool]$demo
    $candidate['_rank'] = [int][bool]$listedIn + [int]$exeExists
    $candidates.Add($candidate)
}
# Not a demo or test name first, then more of the "listed / exe exists" signs, then by path (an ordinal compare).
$sorted = @($candidates | Sort-Object -Property @{ Expression = { $_['_demo'] } }, @{ Expression = { $_['_rank']; }; Descending = $true }, @{ Expression = { $_['project'] } })
foreach ($c in $sorted) { $c.Remove('_demo'); $c.Remove('_rank') }
# The branches (local and remote-tracking, the current one left out, its upstream kept) whose tree holds this
# project's deskcheck.toml: Deskcheck work done elsewhere that setup names before it starts from zero. One
# git cat-file reads every ref; not a git repository, or git missing, gives none.
function Get-DeskcheckTomlBranches([string]$Root) {
    # A warning git writes on stderr ('ignoring broken ref') must not end the list: 'Stop' (the script's) turns the
    # redirected stderr line into a terminating error.
    $ErrorActionPreference = 'Continue'
    # git reads and writes UTF-8; the default console (code page 437, $OutputEncoding US-ASCII) turned a non-ASCII
    # branch name or folder into '?' on the way in and out, and the branch was dropped (measured).
    $consoleEncoding = [Console]::OutputEncoding
    # A native pipe reads the global $OutputEncoding: one set in this function's scope changed nothing (measured).
    $pipeEncoding = $global:OutputEncoding
    $utf8 = New-Object Text.UTF8Encoding $false
    try {
        try { [Console]::OutputEncoding = $utf8 } catch { }
        $global:OutputEncoding = $utf8
        $prefix = & git -C $Root rev-parse --show-prefix 2>$null
        if ($LASTEXITCODE -ne 0) { return @() }
        $current = & git -C $Root symbolic-ref -q HEAD 2>$null
        # The current branch's upstream stays in: a teammate may have pushed the setup there while this clone's
        # branch is behind and has no deskcheck.toml yet; setup then offers git pull, not a switch.
        # Full names (refs/remotes/origin/HEAD is a pointer, not a branch); shown without refs/heads/ or refs/remotes/.
        $refs = @(& git -C $Root for-each-ref '--format=%(refname)' refs/heads refs/remotes 2>$null |
                Where-Object { $_ -and $_ -ne $current -and $_ -notmatch '^refs/remotes/[^/]+/HEAD$' })
        if ($LASTEXITCODE -ne 0 -or $refs.Count -eq 0) { return @() }
        $path = ([string]$prefix).Trim() + 'deskcheck.toml'
        # Windows PowerShell may put a byte order mark before the first line it pipes into git, whatever
        # $OutputEncoding says (measured), so the first line is a throwaway one and its answer is skipped.
        $lines = @('-') + @($refs | ForEach-Object { $_ + ':' + $path })
        $answers = @($lines | & git -C $Root cat-file --batch-check 2>$null)
        if ($LASTEXITCODE -ne 0 -or $answers.Count -ne $lines.Count) { return @() }
        @(for ($i = 0; $i -lt $refs.Count; $i++) {
                if ($answers[$i + 1] -match ' blob \d+$') { $refs[$i] -replace '^refs/(heads|remotes)/', '' }
            })
    }
    catch { @() }
    finally {
        try { [Console]::OutputEncoding = $consoleEncoding } catch { }
        $global:OutputEncoding = $pipeEncoding
    }
}

$doc = [ordered]@{
    schema     = 'deskcheck.project-facts/3'
    status     = if ($sorted.Count -gt 0) { 'found' } else { 'no_source' }
    candidates = $sorted
    deskcheck_toml_branches = @(Get-DeskcheckTomlBranches $ProjectRoot)
}
[Console]::Out.Write((ConvertTo-AsciiJson (ConvertTo-Json -InputObject $doc -Depth 6)) + "`n")
if ($sorted.Count -eq 0) {
    Write-Envelope 'setup.no_source' 'no application source here (.dproj, .dpr, .csproj, .vcxproj, .pro, a Qt or WIN32 CMakeLists.txt, an Electron package.json, a Python GUI pyproject.toml, or a Java pom.xml, build.gradle or build.gradle.kts); Deskcheck tests an application whose source is in the project' ([ordered]@{ project_root = $ProjectRoot })
    exit 1
}
exit 0
