# Install

Everything you need to install Deskcheck by hand: what your machine needs, the adapter for your application's
technology, where each part comes from, and the quick start without the Claude Code plugin. With the plugin,
`/deskcheck:setup` does most of these steps for you: it installs the release archive and wires the adapter into a
test build of your application. The plugin itself installs as its row of
[Where each part comes from](#where-each-part-comes-from) says.

## What you need

Deskcheck runs on Windows only. It is at version 0.1.x: the test file format (format v1) is kept exactly, while the
command line and the libraries may still change.

- Windows x64, with Windows PowerShell 5.1 (part of Windows) and git.
- A license key: sign up at https://account.deskcheck.pro/signup for the free Community License; the key comes by email.
  Deskcheck checks the key online before each run, so the computer needs internet access to `license.deskcheck.pro`.
- A primary display at 100, 125 or 150 % scaling on the desktop a run drives: `run`, `catalogue` and `check` refuse any other.
- Nothing for the runner of the release archive: it carries its own .NET runtime. The dotnet tool `Deskcheck` (below)
  needs the .NET 9 Desktop Runtime (and the .NET 9 SDK or later to install it). Only when `/deskcheck:setup` finds a clone of
  the Deskcheck source repository, which is private (the plugin runs from one or was installed from one, the project lies inside it, or `-DeskcheckRoot` names it) does it build the runner, with the .NET 9 SDK, which it installs in your profile when it is missing.
- Your application's own build tools, nothing more: Deskcheck needs no compiler or toolchain of its own.
- For the VM fleet (optional, offered after the first case): Hyper-V, so Windows Pro, Enterprise or Server (not Home),
  and administrator rights to turn it on; a Windows evaluation VHD of about 10 GB, which `/deskcheck:golden` offers to
  download into `%LOCALAPPDATA%\Deskcheck\downloads` (about 11 GB free on that drive, or name another folder); the
  download aside, about 105 GB free on the `%ProgramData%` drive (the build needs about 65 GB of it, which the images
  and the first VM then keep, and 40 GB more stay free) plus 10 GB per further VM; and Python 3.11 or later for the
  plugin's host rule; `/deskcheck:setup` installs Python at that step, or earlier on its first step's offer.
- Claude Code from a normal terminal or an administrator one. From a normal terminal each step that needs admin
  (Hyper-V, the golden image, the lanes, the fleet record) asks once through a UAC prompt; from an administrator
  terminal Claude Code runs elevated, those steps show no prompt (the skills say so), and everything Claude runs
  there has administrator rights.
- For the Journal (optional: a project turns it on with a `[journal]` table, and a machine records it with
  `record = true` in its own `deskcheck.local.toml`): Python 3.11 or later on that machine. Without Python
  the plugin's hooks do nothing.

## Adapters

Each adapter is tested against open-source applications or, for FMX, a sample (and the VCL adapter also
against a DevExpress demo of Deskcheck's own); their test projects, with what was proven on each (L1 or L2) and
where its fleet runs are recorded, are kept in the Deskcheck source repository, which is private, and are not
published.

| Technology | Adapter | Tested with | Tested against |
| --- | --- | --- | --- |
| Delphi | VCL (in-app) | Delphi 2010, 10.3, 12 and 13 (Win32), Delphi 12 (Win64) | HeidiSQL, Inno Setup (the IDE and the Setup wizard), a DevExpress VCL demo (it needs your own DevExpress licence) |
| Delphi | FMX (in-app) | RAD Studio 13 (Win32); on 10.3 and 12 the self-tests only, the sample is built with 13 | FmxDemo (sample) |
| C# | WinForms (in-app), WPF (in-app) | .NET 8 and later, tested on .NET 9 (an application on .NET Framework or .NET 5 to 7 keeps UI Automation) | ShareX (WinForms), ScreenToGif (WPF) |
| C++ | Win32 (in-app) | C++17, MSVC (Visual Studio 2022) | Notepad++ |
| C++ | Qt 6 Widgets (in-app) | Qt 6.10, MSVC (Visual Studio 2022); a Qt Quick (QML) application keeps UI Automation | QtDemo (sample), Tiled |
| Python | Tkinter, Qt 6 Widgets (in-app) | Python 3.11 and later; Tk 8.6 and 9.0, PyQt6 or PySide6 | Thonny (Tkinter), novelWriter (PyQt6) |
| Java | Swing, JavaFX (in-app) | Java 25 and later (Temurin 25), OpenJFX 26 | jadx-gui (Swing), JabRef (JavaFX) |
| Any | UI Automation | any application UI Automation can see | qBittorrent (Qt) |

"Tested with" names the versions the adapters are tested on, not a limit. A newer one (a later Delphi, for
example) most likely works as it is; when it does not, open an issue: an adapter is a small module, and a
new version is quick to add.

## Where each part comes from

| What | How |
| --- | --- |
| Deskcheck | One archive, `deskcheck-<version>.zip`, from the [GitHub releases](https://github.com/Deskcheck/claude-plugin/releases), with its `deskcheck-<version>.zip.sha256`: the runner (`runner\deskcheck.exe`, with its own .NET runtime), the VM fleet module and the in-app adapters of every technology (`adapters\<technology>`, each with its README; the .NET adapters as packages in `nuget\`), and the Claude Code plugin (`skills\claude`, with `.claude-plugin\marketplace.json`). `/deskcheck:setup` downloads it, checks its SHA-256, unpacks it to `%LOCALAPPDATA%\Deskcheck\releases\<version>` and wires the adapter your application needs into a test build. With the plugin installed from the unpacked archive (the plugin row), `/reload-plugins` and then `/deskcheck:setup` install the release from that folder with no download, copying it to `%LOCALAPPDATA%\Deskcheck\releases\<version>`. By hand: unpack it anywhere and run `runner\deskcheck.exe` from your project folder; it finds the project (the folder holding `deskcheck.toml`) from the current folder. Unpacked with Explorer, every file carries the zip's Mark of the Web, and Windows PowerShell refuses the fleet module while it is there: clear it once with `Get-ChildItem -LiteralPath "<folder>" -Recurse -File \| Unblock-File` (setup's own copy in `%LOCALAPPDATA%\Deskcheck\releases` is cleared for you). On a clean Windows client the execution policy is `Restricted`, so allow scripts in the window that imports the module: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` (the fleet README's "Importing the module"). A later archive, with its `.sha256` beside it: `/deskcheck:update <path to deskcheck-<version>.zip>` in your project installs it beside the earlier releases and moves the plugin to it; restart Claude Code, then `/deskcheck:update` with no argument copies the new runner into the project and runs `deskcheck doctor`. `/deskcheck:update rollback` goes back to the newest installed release below the plugin's version the same way. A plugin installed from a clone of the Deskcheck source repository is never moved. |
| The runner as a dotnet tool | The dotnet tool `Deskcheck` on nuget.org: `dotnet tool install -g Deskcheck` (or `dotnet tool update -g Deskcheck` for a later release; a local tool: `dotnet new tool-manifest`, then `dotnet tool install Deskcheck`). A local tool runs as `dotnet deskcheck`; after a global install, open a new window so `deskcheck` is on your `PATH`. Each release's install check installs it from nuget.org before the plugin marketplace offers the release. It is the archive's runner, framework-dependent, so it needs the .NET 9 Desktop Runtime, on Windows x64. Installed globally or as a local tool, it finds the project from the current folder only. In a fleet VM the fleet pushes its own build of the runner, never the archive's or the tool's. Inside a nested VM with hardware shadow stacks the tool's `deskcheck.exe` (the SDK's shim) may fail to start; use the archive's runner there. Offline, use the archive's `runner\deskcheck.exe`. |
| The VM fleet | In the archive: `fleet\Deskcheck.Fleet` (Windows PowerShell 5.1, Hyper-V), with its guide `fleet\README.md`. The module `Deskcheck.Fleet` is also on the PowerShell Gallery: `Install-Module Deskcheck.Fleet -Scope CurrentUser` in Windows PowerShell 5.1 (`Update-Module Deskcheck.Fleet` for a later release; without `-Scope CurrentUser` it needs an elevated window), then the execution policy step of the archive row before `Import-Module`; each release's install check installs it from there before the plugin marketplace offers the release. From the plugin, `/deskcheck:setup` offers the fleet after the first case: `/deskcheck:golden` builds the golden image and `/deskcheck:lanes` the VMs. By hand, without Claude: the fleet README's "The golden image and the lanes by hand" (the unpacked release as `-DeskcheckRoot`, the project's runner first). |
| The in-app adapters | In the archive: `adapters\delphi-vcl` (the Delphi VCL units), `adapters\delphi-fmx` (FireMonkey, with the VCL folder's shared units; RAD Studio 13, Win32; it also compiles with 10.3 and 12), `adapters\win32` (C++17 static library, MSVC; CMake or a list of sources), `adapters\qt` (Qt 6 Widgets, CMake; it compiles `adapters\win32\src` in place, so the two folders stay side by side), `adapters\python` (`deskcheck_adapter`), `adapters\java` (`deskcheck-java.jar`, Java 25 or later; 17 and 21 are planned). The `README.md` in each adapter's folder of the archive says how to add it to a test build: `adapters\delphi-vcl\README.md`, `adapters\delphi-fmx\README.md`, `adapters\win32\README.md`, `adapters\qt\README.md`, `adapters\python\README.md`, `adapters\java\README.md`. |
| The Claude Code plugin | In a terminal: `claude plugin install deskcheck --marketplace Deskcheck/claude-plugin#v<version>` installs the plugin of that release and stays on it. The same line works inside Claude Code: `/plugin install deskcheck --marketplace Deskcheck/claude-plugin#v<version>`. To move to another release: `claude plugin marketplace remove deskcheck`, which also uninstalls the plugin in every scope and deletes its saved options, then the same line with the new version (with `--scope project` or `--scope local`, in that project's folder, if you had it there). `/deskcheck:update` replaces the pinned address with the folder of the release it installs. `<version>` is one of the [GitHub releases](https://github.com/Deskcheck/claude-plugin/releases). Then `/deskcheck:setup` in your project. Or in Claude Code: `/plugin marketplace add Deskcheck/claude-plugin`, then `/plugin install deskcheck@deskcheck`, then `/deskcheck:setup` in your project. A Claude Code session that was already running does not see the new skill (`Unknown skill: deskcheck:setup`): restart Claude Code, or run `/reload-plugins`. A headless session (`claude -p`) can do neither: the skill is there from its next run (a new `claude -p`, or `claude -p --resume <session id>`). From a local folder: a clone of the plugin repository `Deskcheck/claude-plugin` or of the Deskcheck source repository (private), or the unpacked release archive (it holds `.claude-plugin/marketplace.json` and the plugin): `claude plugin marketplace add <folder>`, then `claude plugin install deskcheck@deskcheck`; unpack the archive to a folder on a local drive that exists, such as `%USERPROFILE%\deskcheck-<version>` (`C:\Users\<you>\deskcheck-<version>`; PowerShell spells it `$env:USERPROFILE`), not a CD-ROM, network or removable drive; Claude Code (2.1.337) copies the plugin into its plugin cache at install and runs that copy, so a changed folder needs the plugin installed again (`/deskcheck:update <version>` after a rebuilt release of that version); keep the folder all the same: the marketplace points at it, and setup installs the release from it. Run the `claude plugin marketplace` and `claude plugin` commands yourself: Claude Code's auto mode refused `claude plugin marketplace remove` to Claude as undermining oversight, except `/deskcheck:update`, which runs them after asking, and gives them to run by hand when Claude Code refuses. Adding another folder under the same marketplace name `deskcheck` (the next release's archive, say) points the marketplace at it. From a clone of the Deskcheck source repository (private), setup finds that clone through Claude Code's list of marketplaces (`known_marketplaces.json`, a marketplace added from a folder) and builds the runner from it when the project lies inside the clone or no release of the plugin's version is installed; else it installs the release. From a clone of the plugin repository it installs the release; from the unpacked archive it installs that archive's release from the folder, with no download; `-DeskcheckRoot <clone>` names a source clone. Its skills: `setup`, `update`, `gate`, `new-test-case`, `golden`, `lanes`, `journal`, `autonomy-report` and `presentation`, plus the `lessons-*` an agent reads on its own. |
| Libraries for plugin authors | On nuget.org, and in the archive's `nuget\` folder, a local package source (below); each release's install check restores them from nuget.org before the plugin marketplace offers the release: `Deskcheck.Runner` (the runner library and its extension points), `Deskcheck.Dip` (the DIP messages), `Deskcheck.Adapters.Uia` and `Deskcheck.Adapters.Uia.Core` (the UI Automation adapter and its rule set), `Deskcheck.Adapters.InApp` (the loopback DIP host the in-app .NET adapters share), `Deskcheck.Db.SqlServer`, `Deskcheck.Db.Sqlite`, `Deskcheck.Db.MariaDb`, `Deskcheck.Db.PostgreSql` and `Deskcheck.Db.Firebird` (the SQL Server, SQLite, MariaDB, PostgreSQL and Firebird database engines). |
| The in-app WPF adapter | The archive's `nuget\` (and nuget.org, as the libraries): `Deskcheck.Adapters.Wpf`, referenced by the Deskcheck build of your WPF application. Its guide is the archive's `adapters\wpf\README.md`. |
| The in-app WinForms adapter | The archive's `nuget\` (and nuget.org, as the libraries): `Deskcheck.Adapters.WinForms`, referenced by the Deskcheck build of your WinForms application. Its guide is the archive's `adapters\winforms\README.md`. |
| The samples | The archive's `samples\` folder, and `samples/` of the [plugin repository](https://github.com/Deskcheck/claude-plugin): small applications with their tests, under the MIT License (`samples\LICENSE`), unlike the rest of Deskcheck. `samples\WinFormsDemo.InApp` is a WinForms application with the in-app adapter, one case that passes and one that fails on purpose; its `README.md` says how to build it against the release and run both. `/deskcheck:setup` offers it to a WinForms project before the first case. |

## Check the download

`/deskcheck:setup` and `/deskcheck:update` check the SHA-256 of the archive they download themselves. An unpacked
archive (the plugin installed from its folder) is checked only against the marker inside it, which came in the same
zip, so check the zip by hand before you unpack it. An archive already on disk (setup's
`-Archive`, `/deskcheck:update <zip>`) needs the release's `.sha256` beside it: without one it is refused
(`setup.archive_unchecked`), and only setup's `-NoChecksum`, meant for an archive of your own build, installs it
unchecked. When you download it by hand, take
`deskcheck-<version>.zip` and `deskcheck-<version>.zip.sha256` from the same release, and compare them before you
unpack, in PowerShell in the download folder:

```
Get-FileHash -Algorithm SHA256 deskcheck-<version>.zip
Get-Content deskcheck-<version>.zip.sha256
```

The `Hash` the first line prints must equal, ignoring case, the 64 hex digits at the start of the `.sha256` line
(`<hash>  deskcheck-<version>.zip`); when they differ, delete the zip and download it again. One line that prints
`True` when they match:

```
(Get-FileHash -Algorithm SHA256 deskcheck-<version>.zip).Hash -eq (Get-Content deskcheck-<version>.zip.sha256).Split(' ')[0]
```
 The archive and its
files are not code-signed, so the hash check is what proves the bytes are the release's. Windows marks a downloaded
file as coming from the internet (Mark of the Web), and SmartScreen or Windows may warn when you start a program
from it. Once the hash matches, unblock the zip before you unpack it, so the unpacked files do not carry the mark:

```
Unblock-File deskcheck-<version>.zip
```

## Updating

Release 0.1.5 is the last one you install by hand. From 0.1.5 on, Deskcheck downloads a newer release in the background
after a run and asks once before it switches; 0.1.6 is the first release that comes this way.

**From 0.1.4 or earlier to 0.1.5:** download `deskcheck-0.1.5.zip` and its `.sha256`, [check it](#check-the-download),
and run `/deskcheck:update <path to deskcheck-0.1.5.zip>` in your project. Restart Claude Code and run `/deskcheck:update`
once more, with no argument.

**From 0.1.5 on:**

1. A run or a Claude Code session start says `update: <version> is ready`.
2. Run `/deskcheck:update` and answer its one question, or run the `update switch` command the line shows.
3. The project's runner, the adapter copies you did not change, the fleet module and the plugin move together. `doctor` runs
   before and after, and everything goes back when a check that passed now fails. A PC locked, or a
   Remote Desktop window minimised, meanwhile sends nothing back: the failed `session` check is only shown.
4. Restart Claude Code when it says so, commit the files it names, and build your application with the new adapter.

An adapter copy you changed is never overwritten: `/deskcheck:update` offers to merge it.

The project's fleet wrapper (`.deskcheck\deskcheck-fleet.ps1`) is written again for the new release and keeps its settings.
A wrapper you changed by hand, or one older than 0.1.3, stays as it is and is named: it may run the old release's gate until
`/deskcheck:lanes` writes it anew.

| How Deskcheck came to this machine | How it is updated |
| --- | --- |
| The release archive, installed by `/deskcheck:setup` | As above. |
| The dotnet tool | `dotnet tool update -g Deskcheck` (a local tool: `dotnet tool update Deskcheck`) |
| The fleet module from the PowerShell Gallery | `Update-Module Deskcheck.Fleet` |
| An archive unpacked by hand | `/deskcheck:update <path to the new zip>` in your project |

To turn the update off or to stay on one version, set `version` or `auto = false` under `[update]` in `deskcheck.toml`
(`docs/configuration.md` in the release archive). To go back to the
release before, run `/deskcheck:update rollback`. The commands and what each refusal means:
[Updating Deskcheck](cli.md#updating-deskcheck).

## Use the archive's packages

The archive's `nuget\` folder is a package source with the Deskcheck packages a project's own code references, at
the archive's version: `Deskcheck.Adapters.Wpf` and `Deskcheck.Adapters.WinForms` (the Deskcheck build of an
application), `Deskcheck.Runner` (a project's plugin, built against it), `Deskcheck.Db.SqlServer` (a project's
own host or its tests) and the Deskcheck packages they depend on. Reference them all at one release's version: the
packages of one release work only with each other. nuget.org holds the same packages, so a project that restores from
nuget.org can reference them there with no folder source; the folder is for a build machine offline, or one that must
build against exactly the installed release.

For the folder route, make the folder a package source of the project that references them. For the Deskcheck build of an application,
the adapter's README shows it (the archive's `adapters\wpf\README.md` and `adapters\winforms\README.md`); a plugin,
a host or a test project sets it as below. `/deskcheck:setup` installs the release to
`%LOCALAPPDATA%\Deskcheck\releases\<version>`; on a build machine, set `DESKCHECK_ROOT` to the folder the release
is unpacked to:

```xml
<PropertyGroup>
  <DESKCHECK_ROOT Condition="'$(DESKCHECK_ROOT)' == ''">$(LOCALAPPDATA)\Deskcheck\releases\<version></DESKCHECK_ROOT>
  <RestoreAdditionalProjectSources>$(RestoreAdditionalProjectSources);$(DESKCHECK_ROOT)\nuget</RestoreAdditionalProjectSources>
</PropertyGroup>
<ItemGroup>
  <PackageReference Include="Deskcheck.Runner" Version="<version>" ExcludeAssets="runtime" />
</ItemGroup>
```

A plugin excludes the runtime assets, as above: the runner that loads it brings its own `Deskcheck.Runner`. A host
or a test project references its packages (`Deskcheck.Db.SqlServer`, say) without `ExcludeAssets`, since it runs
them itself. Without a source that holds a package, the restore stops with `NU1101: Unable to find package <id>`
(`NU1102` when nuget.org has other versions of it). If the solution's `nuget.config` maps packages to sources
(`packageSourceMapping`), add the folder there instead, as a source with the pattern `Deskcheck.*`.

## Quick start without the plugin

You need the runner (the archive's `runner\deskcheck.exe`, or the dotnet tool, [above](#where-each-part-comes-from)) and
your application's exe. The run drives the mouse and keyboard of the desktop it runs on: use a test machine, or the
fleet. That desktop's primary display must be at 100, 125 or 150 % scaling: `run`, `catalogue` and `check` refuse any other, and
`doctor`'s `dpi` line says what to change. In your application's project folder, with `deskcheck` on your `PATH` (or
called by its full path; the archive's `runner` folder added to `PATH` puts it there; a local dotnet tool: `dotnet deskcheck` for each `deskcheck`):

```
deskcheck license set <your key>
deskcheck license status
deskcheck init --exe <your exe> --main-window <id>
deskcheck doctor
```

`license set` checks your license key online once and keeps it for this machine; `license status` shows the license's
kind, licensee and end date. Without a key, `run`, `record`, `catalogue`, `check`, `locate` and `conformance` refuse to
start with exit 4 (`license: no license key on this machine`); a build agent with no person at it sets
`DESKCHECK_LICENSE_KEY` instead. No key yet: a free Community License for one named person: sign up at
https://account.deskcheck.pro/signup. Licenses for approved open-source projects and for beta testers, and purchase,
are on request (license@deskcheck.pro). `init` writes `deskcheck.toml` and the `gui-tests` folder in the current folder;
`doctor` checks the configuration, the exe and the display, one line per check. A capture fills in a catalogue whose
header is already written, so write `gui-tests/catalogues/<id>.catalog` with two lines,
`# catalogue: <id>` and `# window: 800x600`: any size will do, the capture records the live window's size (at a display
scaling of 125 or 150 % in `scale-<n>/<id>.catalog`, and this file stays its header). Then start the application and
capture its main window with `deskcheck catalogue <id> --attach`, write your first case beside it, and run it with
`deskcheck run case <name>`.
`run` prints `run report: <path>`; that `report.txt` says

```
Result: PASSED
```

and the exit code is 0 (1 when a case failed). Every verb is in the [command line reference](cli.md).

## An application that asks for administrator rights

An application whose manifest says `requestedExecutionLevel level="requireAdministrator"` cannot be started by a
runner that is not elevated: Windows refuses the start with error 740, and `deskcheck run` says so with the remedy.
`deskcheck doctor` warns about it before a run, on its `elevation` line (a warning, not a failure); the line also
warns for `highestAvailable` when you are an administrator and the runner is not elevated.

- **On the desktop:** start the runner from a PowerShell window opened with **Run as administrator**.
- **On the fleet:** add `"gui_user": "administrator"` to `gui-tests/prerequisites.json` (schema
  `deskcheck.app-prerequisites/2`), rebuild the golden image and make the lanes again from it. The golden then
  puts the lanes' console account into Administrators, and the fleet starts this project's runs elevated. A lane
  whose console account is not an administrator (a golden built before the declaration) refuses the run with exit 71
  before anything is pushed. The application is not rebuilt. An elevated run is an administrator to the lane's SQL
  Server too: Windows authentication signs it in as `sysadmin`, through BUILTIN\Administrators.

A project that does not declare it stays as it was: its runs start unelevated, also on a golden whose console account
another project made an administrator. There an application whose manifest says `highestAvailable` fails with error
740 too, so its project declares `gui_user` as well (the archive's `fleet\README.md`, "The gate").

The golden reads the declaration from the project folder it holds (the main checkout, not a worktree), when it is
built for that project (`-ProjectRoot`); a build for another project of the group keeps the membership the old golden
recorded for it. Explorer runs
unelevated, so a `drop` step cannot drag a file into an elevated application: Windows blocks a drag from a lower
integrity level.

## What a passed run does not prove

`Result: PASSED` says that the case reached its end and every assertion in it held. Four things it leaves to the
case's author:

- **That the case can fail.** An assertion that already held before the case's first action passes whatever the
  application does. Show every new or changed case red once: run it with its input changed (another text typed, the
  deciding action taken out) and the assertions as written, and see exit 1 at the assertion that states the outcome.
  The plugin's `new-test-case` skill does this for the cases it writes and reports the failed control run.
- **A message box Windows draws, raised by the last action.** After a case's last action the run fails on a window in
  front that nobody named, except a box of the common dialog's window class (`#32770`): a WinForms or WPF `MessageBox`,
  a VCL application's default exception box, a task dialog. The run cannot tell it from a file dialog the case leaves
  open, so the assertions read the form under it and the case can pass. End such a case with a line that names the
  box (`assert message current == <name>`, `dismiss`, `answer`), or with one more action on the form underneath
  before the assertions: an action fails on a box nobody named.
- **An error box that comes up late, after the last action.** The run waits for the application's main thread to answer
  before its last look at what stands in front. It does not judge a box that a timer or a background thread raises after
  that look, or one behind work that keeps the main thread busy for longer than about 5 s. It can also miss one behind work
  during which that thread still answers: work that handles messages as it goes, or, with the `win32`, `wpf`, `winforms` and
  `uia` adapters, a wait such as `Task.Wait` on the main thread. A run that cannot confirm the
  application's controls does not wait at all. End such a case with a line that waits for what the work leaves on the screen.
- **That the application was built from the sources as they are.** The run tests the exe at `[app] exe`, whoever
  built it and whenever. On the fleet, a wrapper that names the application's sources (`-SourceDir`,
  `-SourceFilter`; the plugin's `lanes` skill writes them) refuses a run whose build is older than the newest source
  file (exit 71) unless `-AllowStaleExe` says the older build is meant; the build's time is the exe's, or that of the
  newest file the wrapper's `-BuildFile` names (a .NET application's dlls, a Delphi application's packages). It
  compares file times, not content: a build file the wrapper does not name, a build that wrote only one of the named
  files (the newest stands for all of them), an exe
  built in another worktree, a wrapper that names no sources, or a second application of the project (only the
  default application's exe is compared) is not caught. The provenance header's `exe built`,
  `exe sha256` and `build sha256` lines say which build ran: the last is one hash over the files pushed with the
  exe (for an exe pushed alone, not its `.build.json`), and it tells apart two builds whose exe is the same (a .NET exe is a launcher).
