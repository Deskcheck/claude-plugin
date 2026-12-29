---
name: setup
description: Use to set a developer's project up for Deskcheck from zero, step by step - what Deskcheck uses, the project's technology and adapter, the runner, deskcheck init, the agent pointer section, a first test case of their own application run and shown - then offer VMs. Triggers on "set up Deskcheck", "set this project up for Deskcheck", "first Deskcheck test", /deskcheck:setup.
---

# Setup

This skill leads a developer from their own project to a first test case of their application, run and shown,
and ends with the offer to move GUI work into VMs. Deskcheck itself comes as one release archive,
`deskcheck-<version>.zip` (the runner, the VM fleet module and every adapter), which step 1 installs; a
Deskcheck clone serves instead when the plugin runs from one or was installed from one (Deskcheck's own
development). It works from the project's root. Every step checks first, does only what is not done yet, and
says what it did and what it skipped before the next one starts, so running this skill again on a half-set-up
project goes on where it stopped. Every question goes through `AskUserQuestion`, one decision per question.
Every script prints one JSON object: read it with `ConvertFrom-Json`, never by matching its text. A script's
exit 1 puts an envelope `{"code", "message", "details"}` on stderr, and exit 2 is a usage error: report it,
and stop. When the setup ends (step 7 without VMs, or step 8), it says that the files it wrote on the branch
are not committed yet: committing them is the developer's step.

The default application's table, in this skill and in `adapters.md`, is the `[app]` table of `deskcheck.toml`,
or, in a project with `[apps]`, `[apps.<default>]`: the table `[apps] default` names, or the only
`[apps.<name>]` table when there is one. Every key of the application's table that setup writes or reads
(`ansi_code_page`, `min_work_area`, `folder`, `args`, ...) goes into, and is read from, the default
application's table; where a step names one as `[app] <key>`, it means that key there. Setup never adds an
`[app]` table beside `[apps]` (the loader refuses the whole file). `ansi_code_page` and `min_work_area` are
keys only the default application may hold: setup never writes them into another application's table (refused
too). The project's code page is `ansi_code_page` in the default application's table, wherever this skill
reads, writes or checks it (the skip checks too).

## Setup answers

The developer's answers about the project are kept in one place, the section `## Setup answers` of
`gui-tests/AGENT-NOTES.md`, one line per key (`- code_page: 1251`), so that a re-run never asks a question
the project already answers. A key that holds one answer per thing names that thing in brackets, and the
bracket part belongs to the key: `- delphi_version[App.dproj]: XE2` (one line per `.dproj`),
`- databases[main]: firebird 3.0, embedded, seed bin/Data/seed.fdb` (one line per database, named as its
`[databases.<name>]` block is or would be - `main` for the only one -, never by its engine, which two
databases may share), `- other_prerequisites[<name>]: ...` (one line per prerequisite). Once
`gui-tests/prerequisites.json` is written, each `databases[...]` and `other_prerequisites[...]` line stays and
reads `in gui-tests/prerequisites.json`:

- **Read first.** Every step reads that section before it asks anything. A question whose key is there is
  not asked: say which recorded answer is used ("`code_page` 1251, recorded"), and go on with it.
- **Written at once.** An answer is written the moment the developer gives it, before anything else: before
  a stop, an install hint, a build or a restart. A changed answer replaces its own key line (the key with its
  bracket part: another `.dproj`'s or database's line stays) and nothing
  else; the rest of the file is only added to, never overwritten (write the file when it is not there).
- **The first write.** The first answer written is setup's first write into the project: the branch
  question of `adapters.md` rule 1 and git's identity (step 2) come before it, also when it is step 1's.
- **The project's, not the machine's.** No path of this machine goes into it: a compiler by its name and a
  Delphi by its version, never by a folder; a dcc32 search path only in forms that name no folder of this
  machine (step 2, "The build").
- **Choices, not command lines.** A build is recorded as the choices it is made of (`build_tool`,
  `base_configuration`, `search_path`, the Delphi's version), never as a finished line: every build line is
  composed when it runs, its code page taken from `ansi_code_page` in the default application's table
  (step 2, "The build"), so no recorded text goes stale.

| Key | The question | Step |
|---|---|---|
| `delphi_version` | which Delphi builds a project whose version the facts cannot tell: one line per `.dproj`, the key naming it (`delphi_version[App.dproj]: XE2`) | 1 |
| `branch` | the branch for everything setup writes: `deskcheck-setup`, `deskcheck-setup-<N>` (when `deskcheck-setup` holds other work), a branch setup switched to, or `in place` | 2, `adapters.md` rule 1 |
| `project` | which candidate is the application (its `project` path) | 2 |
| `base_configuration` | the configuration the developer really builds with | 2 |
| `code_page` | the application's ANSI code page: `not needed`, or `<n>` until step 4 puts it into `ansi_code_page` in the default application's table (then `in deskcheck.toml`, an answer only while `deskcheck.toml` holds that key) | 2 |
| `build_tool` | what builds the base configuration, with what a repeat needs: `dcc32`, `msbuild`, `dotnet build`, `cmake` with its build folder or preset (`cmake, preset release`), or the project's own build script by its path in the project and how it takes the code page (`tools/build.cmd, page as -CodePage <n>`) | 2 |
| `search_path` | a dcc32 build's `-U` folders, in forms that name no folder of this machine | 2 |
| `prerequisites` | an existing `gui-tests/prerequisites.json` confirmed: `confirmed`, or `confirmed, schema 1 kept` | 2 |
| `clean_machine_needs` | what the application reads at start on a clean machine (files, licence, login) | 2 |
| `databases` | each database answer as it comes (engine, version, installer, seed), one line per database, the key naming it (`databases[main]`), until `prerequisites.json` holds them (then each line reads `in gui-tests/prerequisites.json`) | 2 |
| `other_prerequisites` | each other prerequisite answer as it comes (name, version, installer, how), one line per prerequisite (`other_prerequisites[<name>]`), the same way | 2 |
| `devexpress_version` | the DevExpress version: `build 47` or `25.1` | 3, `adapters.md` delphi-vcl |
| `desktop_scaling` | the developer kept a display scaling that refuses every desktop run: `refused`, then `refused, started by hand` once the start by hand showed the main window | 4 |
| `first_case_control` | the control the first case clicks and the window it opens (`<control id> opens <form id>`) | 5 |
| `sample_offered` | the sample of the project's technology was offered: `shown`, `declined`, or `skipped` (the developer said yes but the sample could not run here; a re-run offers it again) | 4 |
| `gui_user` | step 8's answer for the lanes' console account, as it is written into `gui-tests/prerequisites.json` | 8 |

Answers that a project file holds are read from that file instead: the databases, their versions,
installers and seed once `gui-tests/prerequisites.json` is written (until then, the draft lines `databases`
and `other_prerequisites`), and `ansi_code_page` in the default application's table, the main window and the
database table (`deskcheck.toml`). Not recorded: a yes to an action whose result the step's own check finds
next time (an install, a diff written, a file written, packages copied, the pointer section), and an answer
about this machine rather than the project (a clone's path, a change of the system locale, the VM offer); a
re-run asks such a question again only while its check still finds the action not done.

## Steps

1. **What Deskcheck uses.** First Deskcheck itself, the release of the plugin's version:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Install-DeskcheckRelease.ps1" -Mode Show
   ```

   `installed`: say so (with `from`, you may name that folder). `clone`: the plugin runs from a Deskcheck
   clone, or Claude Code installed it from a folder marketplace of a source-repository clone, and the
   project lies inside that clone or no release of its version is installed (Deskcheck's own development, or
   a development version); the clone at `root` is the source, and nothing is installed or downloaded.
   `install`: say what it is and ask once with `AskUserQuestion`; on a yes run it with `-Mode Write` instead
   of `-Mode Show`. With `from` (the unpacked release archive the plugin comes from) it is "installing
   release <version> from <from>, no download": setup copies that folder's release to `root`. Its `sha256`
   then answers `files checked (<n>)`: the folder's marker lists every file of the archive with its SHA-256,
   and each of them was checked in the copy (a file the marker does not list is not). An older release's
   marker lists none, and `sha256` answers `not checked`: say that the archive's own check is then the
   developer's (`Get-FileHash` of the zip against its `.sha256`, before unpacking).
   With no `from` it is one archive of about 60 MB from the GitHub release, unpacked to the `root` it names,
   checked against its SHA-256 first; the developer who has the archive already (offline, or a release
   candidate) adds `-Archive <path to deskcheck-<version>.zip>`, with the release's `.sha256` beside it, which
   is checked. `setup.archive_unchecked` (Show answers it too, before any question): there is no `.sha256`
   beside the archive (`details.expected` names where it was looked for); nothing was changed. Ask the
   developer to put the release's `.sha256` there and run it again; only for an archive of the developer's
   own build, and only on their explicit yes, run it again with `-NoChecksum`: its `sha256` then answers
   `not checked`.
   `setup.download_failed`: show its `details.url` and `details.error`, offer `-Archive` or, when the
   developer has a Deskcheck clone, `-DeskcheckRoot <clone>` on every later setup script (run step 1's
   prerequisites Show again with it first: a clone needs the .NET SDK), and stop if there is neither.
   `setup.archive_mismatch`: show its `details`; nothing was unpacked. Stop, except for the two `details.what`
   below, which say what to run again. With `details.what`
   `plugin_version` the archive is another version than the plugin: on the developer's yes, run it again with
   `-Version <details.actual>`, and pass `-DeskcheckRoot <its root>` to every later setup script, which
   otherwise looks for the plugin's version. With `details.what` `folder` the unpacked release folder could
   not be copied, its copy has no runner, a file its marker lists is missing or changed (named
   `(missing)` or `(differs)`), or its `deskcheck.release/2` marker lists no files (a damaged marker): a
   file in it is locked, unreadable, missing or edited; say which, from
   `details.actual`, ask the developer to close what holds it or to unpack the archive again, and run it
   again.
   `setup.release_in_use`: say which process (or fleet wrapper's
   lease, with its pid) holds it, from `details.process`, and ask the developer to end it.
   `setup.release_swap_failed`: show its `message` (it says where the old folder is) and stop.

   The runner is not checked here: step 4 puts it into the project from the release (or builds it from a
   clone), and its `deskcheck --version` must print 0.1.5 or later. A runner already on PATH changes nothing;
   this skill never uses it. List the parts:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckPrerequisites.ps1" -Mode Show
   ```

   Name every required part of `parts` (`required` true) and whether it is there (`present`, `version`,
   `minimum`): the .NET 9 SDK is required only when the runner is built from a clone, Windows PowerShell 5.1
   and git are checked only. Add the application's own build (step 2), and Hyper-V,
   used if you later choose VMs (not checked here).

   Python (`required` false) is not needed by these steps: Deskcheck itself runs Python only in the plugin's
   hooks, for the Journal (a branch's telemetry, which a project turns on itself) and the fleet's host rule
   (`golden` installs it, from step 8). Say whether it is there. Missing, say plainly what will not work
   without it - the hooks exit at once, and before the VMs or a recording Journal nothing says so: the Journal
   records nothing and the autonomy report has nothing to read, and once the VMs are set up the host rule does
   not refuse GUI actions on this PC. Its `install` null: say to install Python 3.11 or later from python.org
   when wanted, and go on. Otherwise ask once with `AskUserQuestion`: install Python now, or skip it (those
   parts stay off until Python is there; setup goes on either way, it is not a blocker). Install:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckPrerequisites.ps1" -Mode Install -Parts 'python'
   ```

   Installed: say now that Claude Code must be restarted before its hooks find the new Python (until then the
   Journal and the host rule stay off; step 8 shows Python as missing until that restart), and go on.
   `setup.install_failed`, `setup.cannot_install` or `setup.path_shadowed` for Python: report its `message`
   and `details`, and go on as if skipped - these never stop the setup. Skip: go on.
   `status` `ready`: say so, and go on.
   Missing required parts whose `install` is set: ask once with `AskUserQuestion` whether to install them all,
   then install them in one call, the names comma-separated:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckPrerequisites.ps1" -Mode Install -Parts 'dotnet-sdk'
   ```

   Installs go to the developer's profile. A missing part with no `install`, or a no: say what is missing
   and how to get it, and stop. `setup.install_failed`: report its `details`, and stop. The new folders
   are on the developer's PATH for programs started from now on: this setup goes on (the scripts find
   them).

   Then the compiler the application needs, before anything builds. Read the project's facts now (the
   script only reads; step 2 uses the same facts):

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckProjectFacts.ps1" -ProjectRoot .
   ```

   `setup.no_source`: as step 2 says. A candidate with a `toolchain` is a Delphi project: check the one
   step 2 recommends (the first), and the developer's choice again in step 2. `toolchain.delphi` `unknown`
   (neither the package names nor `ProjectVersion` decide it): `compiler_present` means nothing then, as
   it is false whenever the version is unknown. Ask the developer once which Delphi builds it and whether
   it is on this machine (key `delphi_version`, the key naming the candidate's `.dproj`:
   `- delphi_version[App.dproj]: XE2`, one line per `.dproj`; another candidate's line is not this one's).
   Write the version into the Setup answers at once, before anything else (the branch question and git's
   identity check come first, as "The first write" says): installed, go on (the build of step 2 is the check);
   not installed, say the sentence below with the version they named, and stop. A re-run does not ask again
   when the Setup answers hold `delphi_version` for this `.dproj`, or when the project's `Deskcheck`
   configuration exists and builds (step 2, "The build", its test-build form, step 3): say which one it used.
   A known version with `toolchain.compiler_present` false: name the version (`delphi`) and where it was read
   (`source`), and say: "the project builds with Delphi <version>, which is not on this machine:
   install Delphi <version>, or build the test configuration where it is and put the exe with
   its packages here", and stop. `missing_packages` not empty (it is read only once the compiler is
   there): name them as the component libraries to install (by their package names: DevExpress, JVCL
   and the like), and stop: the build needs them. `search_path_unresolved` not empty: the packages were
   not checked, because those library path entries name a folder by a macro the script cannot read; say
   so, naming them, and go on: step 2's base build is the check.
2. **The project.** Before setup writes anything into the project (its first recorded answer, or this
   step's `gui-tests/prerequisites.json`), the branch question of `adapters.md` rule 1 (key `branch`),
   asked once for every adapter, `uia` too: a branch `deskcheck-setup` (one there already:
   `deskcheck-setup-<N>` is an answer). Then
   git's identity, before the first write: read git's `user.name` and `user.email` in the project.
   Either one missing: say so, ask the developer for it with `AskUserQuestion` (never invent one), and
   set it for this repository only, never with `--global`. Setup commits nothing itself; the identity is
   for the developer's own commit. Then find the application's source:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckProjectFacts.ps1" -ProjectRoot .
   ```

   Exit 1 with `setup.no_source`: say that Deskcheck tests applications whose source is in the project, and
   that an application without source is not supported; stop. One candidate: name its `project`,
   `technology` and `adapter`. Two or more candidates: ask which one with `AskUserQuestion` (key
   `project`); they come sorted, each with its `why` (the reason for its place), and the first is offered
   as the recommendation. A Delphi candidate other than the one step 1 checked gets step 1's compiler
   check now. Then the configuration the developer really builds with (key `base_configuration`; ask
   once, the active one offered first: a `.dproj`'s default `Config`;
   skipped when the project already has a `Deskcheck` configuration: say which configuration it
   inherits from, and build that one), and
   how the project builds it (key `build_tool`, below: its own build script, or `dotnet build`, `msbuild`,
   `dcc32` or `cmake`; ask when unsure).

   The code page comes before that build: Delphi reads a source file without a byte order mark in the
   code page of the machine that compiles it, so the strings of an exe built here on another code page
   are wrong. A Delphi candidate's `toolchain.code_page` that is neither null nor 65001 (an ANSI code
   page), or `toolchain.code_page_unknown` true (non-ASCII text in the sources and no code page set):
   ask the application's ANSI code page with `AskUserQuestion` (key `code_page`; `1251` Cyrillic, `1252`
   Western; the found one offered first), with one more answer, "not needed": the sources are
   UTF-8 without a byte order mark, or their non-ASCII text is only in comments. The answer is recorded at
   once, "not needed" too (`- code_page: not needed`), so a re-run whose facts still say
   `code_page_unknown` does not ask again. A number is the project's code page, whose one source is
   `ansi_code_page` in the default application's table of `deskcheck.toml` (in a project with `[apps]`,
   `[apps.<default>]`, never an `[app]` table added beside `[apps]`): a project with a `deskcheck.toml` gets
   that line now (shown first), and the answer is recorded as `in deskcheck.toml`; before step 4 makes the
   file the answer holds the number for `ansi_code_page`, which step 4 writes there; "not needed"
   keeps none, and no `ansi_code_page` is written. Skipped when the Setup answers hold `code_page`, or
   `deskcheck.toml` already has `ansi_code_page` in the default application's table (the page itself: every
   build reads it there).
   A recorded `- code_page: in deskcheck.toml` is an answer only while `deskcheck.toml` holds
   `ansi_code_page` in the default application's table: `gui-tests/AGENT-NOTES.md` is not committed and
   outlives a checkout, so on a branch whose `deskcheck.toml` lacks the key the code page is asked
   again, and the answer replaces that line.

   The build. Setup records the choices a build is made of, never a finished line, and composes the line
   anew at every build it makes or asks for (the base build below, a Delphi test build in step 3, a build
   again after a code page answer or a change of the system locale): `build_tool` and
   `base_configuration` in the Setup answers (written at once, when the developer confirms them; recorded,
   the question of how the project builds is skipped), and the project's code page, read at that build from
   its one source, `ansi_code_page` in the default application's table (before step 4 makes `deskcheck.toml`,
   the `code_page` answer's number). With a code page the line carries it: `--codepage:<n>` on a dcc32 line,
   `/p:DCC_CodePage=<n>` on an msbuild line; dcc32 never reads the `.dproj`, so a `DCC_CodePage` there does
   not reach a dcc32 build, and a build script of the project's own gets it as its recorded
   `build_tool` says the script takes it; a CMake build configures in its recorded build folder or preset.
   A choice a repeat needs and the record lacks is asked once and added to `build_tool`.
   The `Deskcheck` configuration gets `DCC_CodePage=<n>` too (`adapters.md` rule 3), for IDE builds. A Delphi
   build runs `rsvars.bat` first, the one in the folder of the facts' `toolchain.dcc32` for the project's
   Delphi (`toolchain.delphi`, or the recorded `delphi_version` of its `.dproj`): a machine with several
   Delphis then builds with the project's own, where a bare `dcc32` on PATH is the newest. Without a
   `toolchain.dcc32` (a version the developer named), that Delphi's folder is the `RootDir` value of its BDS
   registry key (`Software\Embarcadero\BDS\<n>`, `Software\CodeGear\BDS\7.0` for 2010; HKCU, then HKLM
   `SOFTWARE\WOW6432Node`, then HKLM `SOFTWARE`; the version's `<n>` is in the table at the top of
   `setup/lib/DelphiToolchain.ps1`), and the build runs `<RootDir>\bin\rsvars.bat`; no such key means that
   Delphi is not on this machine (step 1's sentence), never the newest `dcc32` on PATH. `rsvars.bat` and the
   line run in one `cmd /c` (`call rsvars.bat` first): the `%BDS%` and `%BDSCOMMONDIR%` of a `-U` folder
   expand only there. A dcc32 line's
   `-U` folders are the answer `search_path`, in forms that name no folder of this machine: `%BDS%` and
   `%BDSCOMMONDIR%` (which `rsvars.bat` sets), `%DESKCHECK_ROOT%`, or another environment variable. A
   project whose library path needs folders of this machine (DevExpress, JVCL and other component
   libraries installed per machine) builds with `msbuild` after `rsvars.bat` instead, which reads the IDE's
   library path: offer `msbuild` first then. msbuild takes that path only from the IDE's `EnvOptions.proj`
   of this user (`%APPDATA%\CodeGear\BDS\<ver>\` for 2010, `%APPDATA%\Embarcadero\BDS\<ver>\` from XE; the
   facts' `toolchain.env_options_proj`), which the IDE writes at its first start.
   `toolchain.msbuild_library_path` false (and `compiler_present` true): the file is not there, or it is
   stale - `toolchain.env_options_missing` names the registry `Search Path` entries it lacks (the IDE wrote
   it before they were added, by a script say; msbuild then stops with E2202 for the first component
   package). Say so before the build, naming the file (and those entries), and give two ways: open the IDE
   once as this user and close it (it writes the file), or pass the library path on the msbuild
   line as the property the Delphi's target file reads. Never `/p:DCC_UnitSearchPath=`: a property given on
   the msbuild line overrides the `.dproj`'s own `DCC_UnitSearchPath`, so the project's own unit folders are
   lost. Read on this machine in `<RootDir>\bin\CodeGear.Delphi.Targets`: Delphi 2010 (RAD Studio 7.0)
   appends `$(Win32LibraryPath)` after the project's `DCC_UnitSearchPath`, so pass
   `/p:Win32LibraryPath=<path>` (proved on a Delphi 2010 machine); Delphi 10.3 (Studio 20.0) appends
   `$(DelphiLibraryPath)` and, when that is empty, falls back to the IDE's own `lib\<platform>\<config>`
   folder alone, so pass `/p:DelphiLibraryPath=<path>`. Another version may name it differently: read its
   `CodeGear.Delphi.Targets` and `EnvOptions.proj` before you pass one. `<path>` is the registry value
   `Search Path` under the BDS key's `Library\Win32`, else `Library` (HKCU, else HKLM; the order the
   facts script reads), with its macros expanded and every `;` written as `%3B`. An `EnvOptions.proj`
   written before the library path was changed lacks the change: start the IDE again to rewrite it.
   Without one of these Delphi 2010 stops with `E2202 Required package 'vcl' not found`; 10.3 finds `vcl`
   in its own lib folder and stops later, with E2202 or F1026 naming the first component package or unit
   outside it.
   Every other technology's test build is its own section's
   **Build** line in `adapters.md` (a CMake configure with `-DDESKCHECK=ON`, `dotnet build -c Deskcheck`),
   not the base build with a part added.

   Build that base configuration once, as "The build" composes it, before any Deskcheck change, and confirm
   the exe it produces exists. A base build that fails: show the compiler's output, say that it fails
   before any Deskcheck change (fix it first, or pick another configuration), and stop.
   A .NET project whose SDK the first `dotnet` on PATH lacks builds with the one step 1 installed, called
   by its path, `%LOCALAPPDATA%\Microsoft\dotnet\dotnet.exe`.

   `gui-tests/prerequisites.json` is already there (a re-run): show what it says and confirm it once with
   `AskUserQuestion` (key `prerequisites`; a recorded `prerequisites` skips the question, and the file is
   used as it is); ask the questions below only for what it lacks or what the developer changes. A
   schema 1 file (`deskcheck.app-prerequisites/1`, one `database`, no versions or installers) is shown, and
   its upgrade to schema 2 is offered (key `prerequisites`): the versions are asked as below, and it is not
   forced, because a schema 1 file still works (it installs Deskcheck's pinned default and says its versions
   are unknown); a no is recorded as `confirmed, schema 1 kept`.
   Otherwise ask, in one question, what the application needs on a clean machine, besides its own folder,
   to open its main window: its databases (engine, exact version, where the data comes from), any other
   prerequisite (a service, a runtime, a driver), and what it reads at start (a configuration file, a
   licence file or server, data files, a login), and the modules, plug-ins or packages it loads at run
   time (`LoadPackage`, `LoadLibrary`: where each is built, which folders they land in). The databases
   and other prerequisites go into `prerequisites.json` as below. The rest is the answer
   `clean_machine_needs` in the Setup answers of `gui-tests/AGENT-NOTES.md`, written at once
   (step 4 only adds to that file, never overwrites it, but for the one change below); that part is
   skipped when the file already holds it, unless the answer there ends in `unconfirmed`: then the step
   asks again, until a trial start confirms it. Check the developer's answer in the source: search for
   the load calls themselves, not only for literal file names - a `LoadPackage(`, `LoadLibrary(` or
   `SafeLoadLibrary(` (Delphi), an `Assembly.LoadFrom(` or `NativeLibrary.Load(` (.NET), an
   `importlib` call (Python) whose argument is built at run time (a concatenation, `ParamStr(0)`,
   `ExtractFilePath`, `Application.ExeName`, `AppContext.BaseDirectory`, a catalog or base-folder
   variable) - and for files read relative to a folder computed from the exe's path (a language,
   menu or settings file one or more folders above the exe). Follow each such folder to where it lies
   in the checkout, and add what it holds to the answer. Write `none` only when you could run a trial
   start from a copy of the application folder alone (nothing else of the checkout beside it; with a
   fleet readiness record, a lane's first run, which receives only the pushed trees) and it reached
   the main window. When you could not run one, write what the search found and the word
   `unconfirmed`. When a later start from a copy of the application folder alone reaches the main
   window (step 4's trial start, or a lane's first run), replace `unconfirmed` with the confirmed
   answer: the one change step 4 makes to that file.
   The files among them go inside `[app] folder`, the
   folder step 4 names (`adapters.md` rule 6), or into the build's output folder for a .NET build, which
   has no `[app] folder`: a lane receives that folder, and only the `[fleet] push` trees besides it.
   Step 4's trial start proves them (or, when the display scaling refuses the trial start and the developer
   keeps it, step 4's start by hand). The files the application loads or reads at run time outside its folder
   (modules, and data files such as a language file or menu and language folders) are not among the exe's
   imports, so doctor's `exe` check does not see them: each goes into `[app] loads` of `deskcheck.toml` (a
   list of paths or `*` globs relative to the project root, and a folder as an entry ending in `/`, such as
   `"*/lng/"`, for every file in its tree; step 4 writes it), and one outside `[app] folder` goes into a
   `[fleet] push` as well (an entry, or a `*` pattern that names many folders at once, such as `"*/Modules"`;
   the machine's, the project root's
   `deskcheck.local.toml`, or a lane group's `[fleet.groups.<g>]`), or a lane does not receive it.
   Doctor's `loads` line checks each named file's imports in the exe's folders only (Windows does not
   search the folder of the file that loads them: put what they import beside the exe), and warns, or
   on a machine with a fleet readiness record fails, for one a lane would not receive.
   Until `prerequisites.json` is written, each answer about the databases
   and other prerequisites (an engine, a version, an installer and its SHA-256, the seed, a `how`) is
   written at once as it comes, as a draft line of the key `databases` or `other_prerequisites` in the
   Setup answers, before a download, an install hint or any other stop, so a re-run asks only what the
   draft lacks; once the file is written from them, each of those lines reads
   `in gui-tests/prerequisites.json`.
   With a database, look for its default seed in the repository first: a backup (`.bak`, `.sqlite`, `.db`), a
   migrations folder, or SQL scripts that create and fill it. Found: name it and confirm it with the
   developer. None found quickly: ask with `AskUserQuestion` how to create the default seed database
   (restore a backup they point to, run the migrations and a seed script, or a command they give; key
   `databases`, its draft line). The answer is the entry's `data` (`database.data` in a schema 1 file).

   The exact version of everything is asked, not assumed. First list what it finds, to offer as the
   answers: the connection strings and provider names in the configuration, the `*.dproj`/`*.csproj`
   package references, the client DLLs the project ships or loads, and the build's target runtime. Then
   ask the version of each database and each other prerequisite with `AskUserQuestion` (keys `databases`
   and `other_prerequisites`, written at once), major.minor at least (`4.0`, `16.0.4135.4 CU17`); the rest
   of the text is kept as typed. For each one, find its
   installer:

   - Deskcheck's pinned installer for that exact version, where one exists: offer it first. The versions
     Deskcheck pins are the engine table of `fleet\Deskcheck.Fleet\scripts\provision-database-engines.ps1`
     in the Deskcheck source: read it there, and never change it.
   - Otherwise the official download: record its SHA-256 after downloading it once on the host, with its
     https url (or, for a file the project keeps, its path inside the project) as `installer`. An
     installer is never run before its SHA-256 is checked.
   - A database `version` under the engine's minimum is refused, and the answer names the minimum:
     PostgreSQL 13.0, Firebird 3.0. SQL Server and MariaDB have no minimum of their own.

   Keep the answers in `gui-tests/prerequisites.json`, schema `deskcheck.app-prerequisites/2`, committed
   with the project (the lane groups' `golden` installs the same things into a VM):

   ```json
   {"schema": "deskcheck.app-prerequisites/2",
    "databases": [
      {"engine": "firebird", "version": "4.0.7.3271",
       "client": {"library": "fbclient.dll", "version": "4.0.7.3271"},
       "installer": {"url": "https://github.com/FirebirdSQL/firebird/releases/download/v4.0.7/Firebird-4.0.7.3271-0-x64.exe",
                     "sha256": "<64 hex>"},
       "data": "the seed database in db/seed.fdb"}],
    "other": [
      {"name": "VC++ 2022 runtime", "version": "14.44.35211.0",
       "installer": {"url": "https://aka.ms/vs/17/release/vc_redist.x64.exe", "sha256": "<64 hex>"},
       "how": "exit (Start-Process $Installer -ArgumentList '/install','/quiet','/norestart' -Wait -PassThru).ExitCode"}]}
   ```

   `databases` is an empty list when there is none, and `other` is empty when nothing else is needed. The
   `installer` is `{url, sha256}` or `{file, sha256}`, or a list of them installed in order (a base
   installer, then each patch such as a SQL Server CU); a url or file ends in the installer's own file
   name (`.exe` or `.msi` for a database server), never a download page such as `getfile.jsp?fileid=`
   or a `fwlink`: download such a file into the project and name it as a `file` installer. A `file`
   installer must be in git: run `git check-ignore -v <file>` first. When a rule ignores it (a root
   `.gitignore` with `*.exe`, say), tell the developer to `git add -f <file>` or to add a `.gitignore`
   exception for it, because the golden does not get an ignored file. `client` is
   optional and names the library the server's install provides, never one the project ships beside its
   exe. A `sqlite` entry has no installer and no `client`. An embedded Firebird database gets
   `"mode": "embedded"` (the application opens its `.fdb` itself, with the engine's DLLs beside its exe),
   and then has no `installer` and no `client`: there is no server, and the `golden` installs nothing for
   it. A runtime redistributable (a VC++ runtime) is an entry of `other` too: step 4's doctor `exe` line names
   each missing one, and each is added to `other` then. A database entry has no
   `how`: Deskcheck's engine driver installs a database server. An `other` entry needs its `how`, run
   with `$Installer` set to the verified installer's path: a PowerShell command that installs unattended,
   also in the VMs' Windows Server, which has no winget: a silent switch on the installer.
   It waits for its installer and ends with the installer's exit code, as the example does: an installer
   started bare returns at once, and its failure is never seen. Show the file before writing it, and ask;
   a file already there that says the same is skipped. What is missing on this machine for the desktop
   run, and installs in the developer's profile alone, is installed after the developer's yes. Anything
   that installs machine-wide (a database server, a service, a driver): name it and how to get it, and
   let the developer install it before step 5; this skill does not install it.
3. **The adapter.** `uia`: it reads the application from outside and needs nothing in it; skip this step, and
   say the candidate's `reason` (why its in-app adapter cannot go in) when it has one. Every other adapter
   goes into a test build of the application. The adapter's files are in the Deskcheck source: the `source`
   that `Install-DeskcheckRunner.ps1` prints in Show mode (step 4's first call, run now;
   `setup.no_deskcheck_source` there: step 1 was skipped or refused - install the release, or ask for a
   clone's path and pass `-DeskcheckRoot <clone>` from here on). Follow `adapters.md` beside this skill: its
   rules for every technology (a branch `deskcheck-setup`, a test configuration of its own under the
   `DESKCHECK` define, the adapter referenced through `DESKCHECK_ROOT`, the diff before any write, at most
   three build fixes) and the section of the candidate's `technology`: `delphi-vcl`, `delphi-fmx`, `wpf`,
   `winforms`, `win32` or `qt`. The `python` and `java` candidates follow the text below, which
   `adapters.md` points to. `python` (a `python-qt` or `python-tk` candidate): the in-app Python adapter, as
   `adapters/python/README.md` in the source describes. Copy its `deskcheck_adapter` folder into the test
   build and call its `start(root, namer)` once on the GUI thread, after the Tk root or the `QApplication`
   exists; the namer (a function from a widget to a name or `None`) names the windows and the controls a suite
   needs, the main window among them. A Tk application can take the start call and the namer in a plugin of
   its own, a Qt one in a small patch with the namer in a module beside it; either way step 4 launches it
   through a start script. Files copied into the project itself are
   recorded, as `adapters.md` rule 7 says. `java` (a `java-javafx` or `java-swing`
   candidate): the in-app Java adapter, as `adapters/java/README.md` in the source describes. The
   application's source does not change: the test build gets the adapter's jar, and the launcher main
   `dev.deskcheck.adapter.Launch` starts the adapter, then the application's own `main` (a JavaFX
   `Application` without a `main` too). The project may instead call `Deskcheck.start(namer)` once itself; the
   namer names the windows and the controls a suite needs, the main window among them. Check first: an adapter
   already in the project is skipped. Otherwise show the change to the developer's code and project files as a
   diff, ask once with `AskUserQuestion`, and write it only on a yes; then build the test build with the
   section's **Build** line (a Delphi section's is composed as step 2's "The build" says, its code page from
   `ansi_code_page` in the default application's table), and confirm its exe exists.
4. **The runner and the project.**
   - The runner, into the project's `.deskcheck\bin`: copied from the installed release (it carries its own
     .NET runtime), or built from a Deskcheck clone:

     <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
     ```powershell
     powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Install-DeskcheckRunner.ps1" -ProjectRoot . -Mode Show
     ```

     `status` `built`: skip it. `build`: run it with `-Mode Write` instead of `-Mode Show`.
     `setup.no_deskcheck_source` (no release installed and no clone the plugin comes from): go back to step
     1's release install, or ask for a clone's path and add `-DeskcheckRoot <clone>`. A clone named only now
     builds the runner with the .NET 9 SDK, which step 1 did not require: run step 1's prerequisites Show
     again with `-DeskcheckRoot <clone>` first, and install a missing SDK as step 1 says (with
     `-DeskcheckRoot <clone>` too). `setup.build_failed`: report its `details`, and stop. From here on
     `deskcheck` is that runner, `.deskcheck\bin\deskcheck.exe`, called by its path.
   - The license key, before anything that starts the application: `run`, `record`, `catalogue`, `check`,
     `locate` and `conformance` refuse to start without a valid license (exit 4, `license: no license key on
     this machine`), the trial start below included, and a lane runs under this machine's key. Run
     `deskcheck license status --json` (it needs no project; it prints the object and exits 4 for every
     state but `valid`, so exit 4 is an answer, not a failure) and read `state`:
     - `valid`: report the license's kind, licensee and end date in one line (and that it ends soon when
       `warning_period` is true). When `quota` shows `refusal_on` true and `total` at `refusal_limit` or
       above, the first case's run (step 6) would end with 5: report the quota and stop.
     - `no_key`: ask the developer to enter the key once on this machine. Say before they start: in a
       PowerShell window of their own opened in the project folder, not through Claude Code's `!` prompt
       (the key would land in the chat, and Git Bash drops the backslashes of the path), with this line,
       the runner's full path in place of `<runner path>`:
       `& '<runner path>' license set <your key>`
       The key is theirs to type: never ask for it in the chat, never run `license set` with it yourself,
       never put it in a file. Ask with `AskUserQuestion` whether it is done, with the options `entered`,
       `no key yet` and `stop`; a key the developer pastes into the chat anyway is not repeated, not used,
       and the developer is told to enter it in their own window. `no key yet`: say this and stop: a free
       Community License for one named person: sign up at https://account.deskcheck.pro/signup, the key comes
       by email. Licenses for approved open-source projects and for beta testers, and purchase, are on request
       (license@deskcheck.pro). Run setup again when the key is there. A machine with no person at it
       (a build agent) sets `DESKCHECK_LICENSE_KEY` instead. After `entered`, run `license status --json`
       again; still `no_key` means `license set` stored nothing (it was refused with a `license:` line, or
       ended with exit 3, the key could not be stored): ask for the line it printed, report it, and stop.
     - `unreachable`: the license service could not be reached; report the `state:` line of
       `deskcheck license status` and stop: the developer runs setup again when the service answers.
     - `too_many_attempts`: report it and stop without another check (each check counts as an attempt):
       the developer waits a minute and runs setup again.
     - `request_refused`, `unknown_verdict`, `answer_not_verified`: report the `state:` line of
       `deskcheck license status`, which says what to do (update Deskcheck, a proxy in between), and stop.
     - `not_a_valid_key`, `ended`, `key_replaced`: with `key_from` `machine` the entered key is wrong or no
       longer current: report the `state:` line of `deskcheck license status` and offer the `no_key` entry
       above once (a new key replaces the stored one). With `key_from` `environment` the key comes from
       `DESKCHECK_LICENSE_KEY`, which wins over an entered key: report the `state:` line and stop, the
       variable is what to fix.
     - `revoked`: report the `state:` line of `deskcheck license status` and stop.
   - The project: `init` runs only when there is no `deskcheck.toml`; with one, skip it and say so. The
     main window's id is the one its adapter gives it (`adapters.md`, "Ids": a form's `Name`, a WPF window's
     `x:Name` or class, a Qt `objectName`, or a Win32 window's class or namer);
     only a window that `uia` drives gets an alias by its title in `[windows]` of `deskcheck.toml`, and the
     in-app adapters refuse that table. Ask when unsure. A `python` candidate: `<exe>` is a renamed copy of
     the build's `pythonw.exe`, and its start script goes in `[app] args` of `deskcheck.toml` after `init`, as
     `args = ["{exe_dir}\\..\\deskcheck_start.py"]`. The copy's name (`<app>-deskcheck.exe`) is one nothing
     else on the machine uses, because the runner checks that the adapter's pid is the process it started;
     never a `.cmd` or a wrapper exe. The start script puts the adapter on `sys.path` and starts the
     application. The main window's id is
     the one the namer gives it, and there is no `[windows]` table: the python adapter names its windows
     itself, and the runner refuses aliases for it.

     A `java` candidate: `<exe>` is the process that runs the JVM, and the start call
     is `[app] args` of `deskcheck.toml` after `init`: the adapter's JVM options, then
     `dev.deskcheck.adapter.Launch`, the application's main class and its arguments (README, "Start it
     without a source change"). The launched process must keep the JVM in one process, with a name nothing
     else on the machine uses. Use a renamed copy of `javaw.exe`, or a jpackage launcher whose `.cfg` sets
     `win.norestart=true`. Never use a launcher that starts the JVM as a child process. The main window's
     id is the one the namer gives it, and there is no `[windows]` table: the runner refuses aliases for
     it.

     ```
     deskcheck init --exe <exe> --main-window <id> --adapter <adapter>
     deskcheck doctor
     ```

     Give `<exe>` relative to the project folder (the one `deskcheck.toml` goes into), with the application or
     its build output inside the project: a lane receives only the project, and the fleet refuses an absolute
     `exe`.

     With the project writes of this step, say what `init` writes: `deskcheck.toml`, the `gui-tests/`
     folders with their README files, and three lines it appends to the project's root `.gitignore`
     (`deskcheck.local.toml`, `.deskcheck/` and the artifacts folder, `gui-tests/artifacts/`; a line already
     there is not added twice).

     With `init` skipped, check these lines: without them git takes the run output, the databases and backups
     under `.deskcheck/` and this machine's own settings with the next commit. Run, in the folder that holds
     `deskcheck.toml`:

     ```
     git check-ignore --no-index deskcheck.local.toml .deskcheck/x <artifacts>/x
     ```

     `<artifacts>` is the folder `artifacts` beside a folder of `cases` of
     `deskcheck config --resolved --json` (`gui-tests/artifacts` for `gui-tests/cases`), one path for each; a
     wildcard stays as written, in quotes. The command prints every path git ignores, and ends with exit 1
     when it prints none; a path it does not print is missing. Exit 128 with `not a git repository`: say so
     and go on; any other refusal: report it. Show the missing lines (`deskcheck.local.toml`, `.deskcheck/`,
     `/<artifacts>/`; with a `[journal]` table, those of the next paragraph) and ask once with
     `AskUserQuestion` whether to add the missing lines to the `.gitignore` in that folder; none missing: say
     so. After a yes add them on lines of their own, keep every line that is there, and run the command again:
     it prints every path now. After a no, go on, and say what the next commit can take.

     A project with a `[journal]` table keeps its Journal in git, in `<journal>`: the table's `dir`, by
     default `.deskcheck/journal`. When that folder lies under `.deskcheck/`, its lines are `.deskcheck/*` and
     `!<journal>/` in place of `.deskcheck/`, which hides the Journal from git; a `.deskcheck/` that is there
     already is shown and replaced with the same question. Afterwards
     `git check-ignore --no-index <journal>/x` prints nothing; when it prints the path, a rule still hides the
     Journal (a deeper folder, a rule in a folder above): show `git check-ignore -v --no-index <journal>/x` to
     the developer and go on.

     An ignore line does nothing for a file git already tracks. Run
     `git ls-files -- deskcheck.local.toml .deskcheck '<artifacts>/*'`: name each file it prints outside
     `<journal>`, say that git keeps taking its changes, and leave `git rm --cached` to the developer.

     `--adapter` is the candidate's `adapter`. An exe that needs the files beside it (any test build but a
     .NET one) gets `folder` in `[app]`, as `adapters.md` rule 6 says, so a VM receives the whole folder.
     Then the lines step 2's answers add to `deskcheck.toml`, shown before they are written:
     `ansi_code_page = <n>` in the default application's table when step 2's `code_page` answer is a number
     (with `[apps]`, the line `ansi_code_page = <n>` goes into `[apps.<default>]`, not an `[app]` table;
     the answer line then becomes
     `- code_page: in deskcheck.toml`: the page has one source from here on, an answer only while the key is
     there), and step 2's database. A
     server database becomes `[database]` (`provider`, `reserved`, `seed`), as `docs/configuration.md` in the
     Deskcheck source says. An embedded Firebird database becomes `[database]` with
     `provider = "firebird"`, `reserved` (the project's name for it, also the marker's value),
     `embedded = true`, the seed `.fdb` as `seed`, and
     `instance`, the file the application opens. Prefer `instance` in `deskcheck.toml`, relative to
     `[app] folder` (e.g. `instance = 'Data\APP.FDB'`; without a folder, to the exe's folder): every machine
     finds it in its own copy of the application, a lane where it receives that folder; with `instance` and
     `seed` in `deskcheck.toml` no `deskcheck.local.toml` is needed. What a lane receives is said once, in
     `docs/database.md` in the Deskcheck source ("An embedded Firebird database", Location): in short, the
     seed `.fdb` goes inside `[app] folder`, or into a `[fleet] push` entry of its own - the file itself, or a
     folder that holds no other pushed entry and is not inside `[app] folder` (the project-root
     `deskcheck.local.toml`'s
     `[fleet]`, or `[fleet.groups.<g>]` for a pinned lane group); a `db\` folder beside the application
     reaches no lane, and the first prepare there refuses. Doctor checks `deskcheck.toml`'s own `instance` and
     `seed` against what a lane receives (its `embedded-instance` and `embedded-seed` lines warn, naming those
     trees). An embedded database has no server, so the runner opens no connection to it: a case's
     `assert sql` and `sql` lines, a suite's fixture and a plugin's database hooks fail when they run. Say so
     to the developer before you write the block: cases that check the database need a Firebird server
     instead - a block without `embedded = true`, e.g. a private Firebird server on `127.0.0.1:3051` with the
     application's database file as its seed, run as a Windows service that the block's local `service` key
     names (a server started by hand, `firebird.exe -a`, is gone after a restart: `docs/database.md` in the
     Deskcheck source, its Firebird part, says how to install it). Doctor's `embedded-sql` line fails naming
     each such line of the cases on an embedded database; when it fails,
     ask the developer which way (a server block, or those lines out of the cases) and never take a line
     out of a developer's case on your own.
     When the application signs in with a login of its own,
     the database is a named block, not
     `[database]`: the login placeholders stand only in a `[databases.<name>]` block's `app_args`
     (`[database]` has none, and `[app] args` refuses them). Write the same keys as `[databases.main]` (the
     only block is the one every command uses), with `app_login = "<login>"` and
     `app_args = ["<the application's login option>", "{database.app_login}"]`. That login needs no password
     unless `app_args` also pass `{database.app_password}`; only then is `DESKCHECK_DB_PASSWORD_<login>`
     needed, set on this machine. On lanes a password for an embedded login is not supported yet (nothing
     sets that variable there: the golden's database engine provisioning sets one for a server's logins
     only): say so to the developer. A full path for this machine alone goes in the project-root
     `deskcheck.local.toml`, which wins here, under its `[database]` (or `[databases.<name>]`) keys:
     `instance` for the file the application opens and `seed_path` for the seed (`seed`, `provider` and
     `reserved` belong in `deskcheck.toml`; the runner refuses `seed` in the local file); a lane uses the
     relative `instance` in `deskcheck.toml` (no
     machine file gives an embedded block one: it is shared by every project on the machine). Every reset
     (each `prepare`, each suite) replaces that file with the seed, so say so before
     anything else, and offer a test file of its own when the application can open another one:
     `{database.instance}` in `[app] args` (`{database.file}` in a
     block's `app_args`), or the application's own configuration (an application that reads the path from
     its own INI file and takes no argument: a Firebird alias beside the engine, as the lesson "Database
     path in the app's INI" in `lessons-adding-an-application` says). Never the developer's real database:
     inside `[app] folder` the push carries the file to every lane, where the seed is restored over it at the
     first prepare, and a file a developer works in is lost at the first reset. A file already there is not
     reset until it is claimed: ask the developer to run `deskcheck db adopt` once on this machine (a person's
     step, never the agent's), and only for a file whose data may be lost; a missing file is made from the
     seed.
     The developer runs it in a PowerShell window of their own, opened in the project folder, not through
     Claude Code's `!` prompt: there its input is redirected and the runner refuses, and Git Bash drops the
     backslashes of a Windows path. Say so before they start, and give the exact line with the runner's full
     path: `& '<runner path>' db adopt` (with `--database <name>` for a named block).
     Then add the runner's path to `gui-tests/AGENT-NOTES.md` (write the file when it is not there; never
     overwrite what step 2 put in it) and point `[agent] notes` of `deskcheck.toml` to it, unless both are
     there. Report every line `doctor` prints; a failed check is fixed before the trial start below (the
     `dpi` line has its own way, below).
     The text line of the `exe` check names only the first files: when it has
     `- the full list: deskcheck doctor --json`, run `deskcheck doctor --json`
     and take every file from the `files` array of the `exe` check. Add each `[app] loads` entry of step 2
     to `deskcheck.toml` (shown first, like the other lines above), then run `doctor` again; its `loads`
     line (after `exe`, with its own `files` array) fails a pattern that matches no file, names what
     a matched file imports and cannot find, and warns about a matched file a lane would not receive
     (fails on a machine with a fleet readiness record). The `dpi` line is the exception on a
     machine with a fleet readiness record: the cases run in the fleet's VMs, so this desktop's own
     display scaling does not stop them - report the line and do not ask the developer to change it.
     Without a record, read the `dpi` line before the trial start below (`deskcheck catalogue <MainForm>`):
     the `dpi` line passes at 125 and 150 % for every adapter, whether the exe is built yet or not. A
     Delphi application that is DPI unaware or system aware (a Delphi 2010 default manifest declares no
     awareness) runs there too: Windows stretches its window, so its pictures are slightly blurred, the
     same on every run, and the adapter converts its rects to the screen's pixels. A `fail dpi` line
     names a scaling the runner does not support (100, 125 and 150 % are), or a session signed in at
     another scaling than the display's. Report the line, pass or fail, and ask nothing yet: the
     scaling question comes only when the trial start is refused for the scaling (as it is at such a
     scaling, or with an adapter older than Deskcheck's conversion, which declares 100 % only in an
     application that is not per-monitor aware).
     The `exe` line failing lists the files the exe loads that are missing: copy a Delphi exe's runtime
     packages beside it as `adapters.md` rule 6 says, add a named redistributable to `other` (step 2),
     then run `doctor` again. The `exe` line warning `found only on this machine's PATH` names files this
     machine finds through a PATH folder a lane does not have (the Windows folder and its subfolders count
     as the system's and are never named): for a Delphi build with runtime packages, the `.bpl` files
     from Delphi's `bin` or a component library's folder, copy them beside the exe, into `[app] folder`, as
     `adapters.md` rule 6 says; another file goes beside the exe too, or its runtime into `other` (step 2);
     then run `doctor` again. Its other warning, `Delphi runtime packages found only in this machine's
     system folder`, names the packages the Delphi installed here put in `SysWOW64`, which a lane, with no
     Delphi, does not have: copy them the same way (rule 6), then run `doctor` again.
     The `codepage` line failing (this machine's code page is not
     `ansi_code_page`): ask with `AskUserQuestion` before the system locale is changed (the line's remedy
     names the command, which the developer runs). The change needs a restart of Windows: never restart
     without a yes from the developer; they restart, and `/deskcheck:setup` goes on at this step, where a
     test build made before the code page was set is built again (step 2, "The build"). On a
     machine with a fleet readiness record the cases run in VMs whose locale the `golden` sets: report
     the line, and a no means going on with runs in the VMs only. Without a record, a no stops here:
     every desktop run refuses until the code page matches.
     Then the display that runs the application. On a machine with a fleet readiness record skip this
     and say the cases run in the lanes. Otherwise run `deskcheck display`; with one display, say which
     one and go on. With more than one, show the list and say that the cases run on the primary display
     (the line marked `primary`); ask nothing, since the runner uses the primary only. A primary display
     under 1280x720 (its size in that list): say that catalogues captured there are tight and that the
     VMs run at 1920x1080, and offer `min_work_area = "<W>x<H>"` in the default application's table (the
     size the main window needs), so a run on a smaller work area is refused instead of failing.
   - The agent pointer section, a short section in the project's agent instruction files that points to
     Deskcheck's lessons. Plan it:

     <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
     ```powershell
     powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Add-DeskcheckPointer.ps1" -Mode Show
     ```

     `set-up`: skip it and say so. `refused`: show each refusal's `file`, `message` and `would_add`, and
     go on without it. `plan`: show each file's action and its `section` (`diff` for `replace`), ask once
     with `AskUserQuestion`, and on a yes write it with one `<file>=<hash>` per written file, exactly as
     Show printed them (a file whose `ignored` is true is one git ignores: say that it stays local and is
     never committed):

     <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
     ```powershell
     powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Add-DeskcheckPointer.ps1" -Mode Write -Expect 'CLAUDE.md=sha256:<hash>,AGENTS.md=absent'
     ```

     `setup.file_changed`: nothing was written; run Show again, show the new plan and ask again. Never edit
     or write an agent instruction file yourself: the script writes it.
   - The trial start, which proves the application reaches its main window here with what step 2 asked.
     A code page set after the test build was built (a `DCC_CodePage` added to the `Deskcheck`
     configuration since): build the test build again first, composed as step 2's "The build" says (its
     code page now from `ansi_code_page` in the default application's table), or its strings stay wrong.
     On a machine with a fleet readiness record skip it: step 8 starts the application in a VM. On a
     re-run that finds the main window's catalogue with entries already, skip it too and say so: a capture
     here replaces that catalogue with this desktop's window size (one captured in a VM, say). Otherwise
     say first that the application will start on this desktop for a short while. Write the main
     window's catalogue declaration as `new-test-case`'s "First case from setup" does
     (`# catalogue: <MainForm>` and `# window: <W>x<H>`), then run `deskcheck catalogue <MainForm>`. It
     passes: step 5 finds the main window captured. It fails for another cause than the scaling (that one
     is the next paragraph's): report its text, which names the cause (an
     application that ended before its main window gives its exit code, what Windows said and a
     screenshot; one that is alive but not answering, or does not show its main window, lists its windows
     and quotes a box in front of them - a package or module error there points to `[app] loads`); fix
     what it names (a missing file, a prerequisite, the data step 2 asked for), and run it
     again before step 5.
     When the trial start is refused for the scaling (the adapter's refusal, `physical rects at 125 % - it
     declares them at 100% only`; quote the refusal), ask with `AskUserQuestion` whether to set the display
     to 100 % (Settings > System > Display > Scale; sign out and in when doctor's next line asks for it); on a
     yes run `doctor` again, then the trial start again. A no: write `desktop_scaling` (`refused`) into the
     Setup answers at once; every desktop run stays refused, so the trial start and steps 5 and 6 on this
     desktop are skipped (say so). Prove the start by hand (below), choose the first case's control as step 5
     says, and go to step 7: the VMs run at 100 %, and step 8 makes the first case there. A no to the VMs too:
     setup ends with no first case (say so). A re-run with `desktop_scaling` recorded and no fleet readiness
     record reads `doctor`'s `dpi` line first. It fails: the scaling question is not asked again and the
     trial start is skipped (say so, naming the recorded answer); with `refused, started by hand` the start by
     hand is skipped too, and the re-run goes to step 5. It passes: that does not show the refusal is gone,
     since the line passes at 125 and 150 % also with an adapter older than Deskcheck's conversion, whose
     start is still refused. Run the trial start once. The trial start passes (the display or the adapter
     changed since): remove the `desktop_scaling` line and go on. It is refused for the scaling again: keep
     the recorded answer, do not ask the scaling question again, and go on as for a failing line.

     **The start by hand.** Only after that no: nothing has proved yet that the application starts here with
     what step 2 asked (its files, its prerequisites, the seed), and the golden and the lanes take hours,
     whose first failure is a box in a VM. With a database, run `deskcheck prepare` first: it only restores
     the reserved database from its seed and starts nothing. Then say that the application will start on this
     desktop for a short while, start `[app] exe` by hand in `[app] working_dir` (else the exe's own folder),
     with `[app] args` where there are any, and wait for its main window, or a box in front of it. Expand the
     placeholders as the runner does, each once (a value is never read again): `{exe_dir}` is the exe's
     folder, `{database.instance}` and `{database.reserved}` are `instance` and `reservedDatabase` under
     `database` of `deskcheck config --resolved --json`; each `[app] args` entry is one argument as written.
     With `[databases.<name>]` blocks, the chosen block's `appArgs` follow `[app] args`, and its
     `{database.instance}` and `{database.reserved}` are that block's `instance` and `reservedDatabase` (under
     `databases.<name>` of the same JSON). The runner resolves `{database.host}`, `{database.port}`,
     `{database.file}`, `{database.app_login}` and `{database.app_password}` only at launch: when the args use
     one, or the block to use is not clear, stop and ask the developer. Start it with
     `Start-Process -PassThru`, which gives its process id. It may just end: read `HasExited` and `ExitCode`
     of that process; a non-zero code is the finding, report it (`0xC0000135` is a DLL that is missing: see
     `[app] loads` in step 2). The box Windows shows then is drawn by `csrss`, not the application, so the
     block below, which reads the application's process, does not see it. Read a box's text with `WM_GETTEXT`
     of the box and its controls, or their UI Automation names (the block below prints every window title and
     element name of that process), never with a screen capture: a capture of this desktop takes whatever else
     is on it, and caught private content once:

     <!-- allowed: Add-Type -->
     <!-- allowed: [System.Windows.Automation.AutomationElement] -->
     <!-- allowed: New-Object -->
     <!-- allowed: Write-Output -->
     <!-- allowed: ForEach-Object -->
     ```powershell
     Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
     $ae = [System.Windows.Automation.AutomationElement]
     $byPid = New-Object System.Windows.Automation.PropertyCondition ($ae::ProcessIdProperty, <process id>)
     Write-Output ($ae::RootElement.FindAll('Children', $byPid)) |
         ForEach-Object { $_.FindAll('Subtree', [System.Windows.Automation.Condition]::TrueCondition) } |
         ForEach-Object { $_.Current.Name }
     ```

     Then close the application (end its process when a box holds it). The main window came up: write
     `desktop_scaling: refused, started by hand` into the Setup answers, say so and go on. A box that is not
     the application's normal start (a licence, a missing file, a database error): report its text, stop,
     and solve it with the developer before the golden; a lane shows the same box.
   - **The sample.** Only for the `technology` `winforms` and a runner from an installed release (one from a
     clone: skip this and say nothing): the release setup installed holds a small application of that
     technology with its tests, `samples\WinFormsDemo.InApp`, with one case that passes and one that fails on
     purpose. Any other technology: skip this and say nothing. Below, `<release>` is the release folder of
     step 1 (`%LOCALAPPDATA%\Deskcheck\releases\<version>`, or under `DESKCHECK_RELEASES` when that is set).
     `sample_offered` `shown` or `declined` in the Setup answers: skip it too, a re-run does not offer it
     again (`skipped` is offered again). No fleet readiness record (step 5's check of `fleet-readiness.json`)
     and a `desktop_scaling` in the Setup answers (either value): the sample cannot run on this desktop
     either; skip it, say why in one sentence and write nothing. The two runs count in the license's quota:
     when step 4's `license status --json` showed `quota.refusal_on` true and `total` within 2 of
     `refusal_limit`, skip it the same way, so the first case still has its run. Otherwise ask with
     `AskUserQuestion` (key `sample_offered`): see a passing and a failing run on that sample first
     (recommended), or go on to the developer's own application. Skip: write `sample_offered: declined` and go
     on to step 5. Yes:
     - Check that `dotnet --list-sdks` (or step 1's `%LOCALAPPDATA%\Microsoft\dotnet\dotnet.exe`) lists a
       .NET SDK 9 or later; on the desktop, also that the machine-wide `dotnet --list-runtimes` lists
       `Microsoft.WindowsDesktop.App` 9 or later (the sample starts on a later one too; a user-local dotnet's
       runtimes are not found by an application). With either missing, say what the sample needs, write
       `sample_offered: skipped` and go on to step 5. The build below uses the dotnet that listed the SDK.
     - Copy the release's `samples` folder to `%LOCALAPPDATA%\Deskcheck\sample-runs\<version>` (below:
       `<samples>`; an older copy there is deleted first), so the release stays as it was installed, and
       build `<samples>\WinFormsDemo.InApp` there as its `README.md` says
       (`dotnet build -c Release "-p:DeskcheckReleaseRoot=<release>"`). A build that fails: show its last
       lines, write `sample_offered: skipped` and go on to step 5.
     - Show its two cases, `type-and-save` and then `type-and-save-wrong-text`, as
       [presentation](../presentation/SKILL.md) shows named cases: the project is
       `<samples>\WinFormsDemo.InApp`, `<release>\runner\deskcheck.exe` is `deskcheck`, and each run line
       ends with `--pace 1`, so the run waits a second before every action and check and the developer can
       follow it. They run where the first case will run:
       - No fleet readiness record: say first that the sample will now be driven on this desktop, and that
         the mouse and keyboard belong to it until it is done; then, from the sample's folder,
         `& "<release>\runner\deskcheck.exe" run case type-and-save --pace 1` and
         `& "<release>\runner\deskcheck.exe" run case type-and-save-wrong-text --pace 1`.
       - A record: the sample gets its own runner and fleet wrapper, as the developer's project gets them in
         steps 4 and 8, so the project's wrapper (which names the project's own folder) is never given the
         sample:

         <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
         ```powershell
         powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Install-DeskcheckRunner.ps1" -ProjectRoot "<samples>\WinFormsDemo.InApp" -DeskcheckRoot "<release>" -Mode Write
         powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Install-DeskcheckFleetWrapper.ps1" -ProjectRoot "<samples>\WinFormsDemo.InApp" -DeskcheckRoot "<release>" -Mode Write
         ```

         with `-Group <g>` on the second line when the project's `.deskcheck\deskcheck-fleet.ps1` names a
         `DefaultGroup` `<g>`. `deskcheck-fleet` is then
         `& "<samples>\WinFormsDemo.InApp\.deskcheck\deskcheck-fleet.ps1"`, and the runs, in a lane's window,
         are `deskcheck-fleet -Vm <lane> -Arguments 'run case type-and-save --pace 1'`, then the same
         with `run case type-and-save-wrong-text --pace 1`.

     Show both `Result:` lines from the runs' `report.txt`, and the failing run's `Failures:` line: the
     check, what it expected, what the window showed and its screenshot. Exit 0 and then 1 is the sample
     working; any other result: report it as it is (a lane whose golden lacks a .NET Desktop Runtime 9 or
     later cannot start the sample: name that), it is no stop. Write `sample_offered: shown` and go on to
     step 5 with the developer's own application.
5. **The first case.** Look for the fleet readiness record before any GUI work:

   <!-- allowed: Test-Path -->
   ```powershell
   Test-Path "$env:ProgramData\Deskcheck\fleet-readiness.json"
   ```

   - **A record exists** (`True`): this machine runs its GUI work in its fleet. Say so, choose the control
     and the opened window's form id from the source as below (recorded as `first_case_control`), and go
     to step 8: `/deskcheck:golden` adds this project to the fleet, and its first case is written and run
     in a VM. Never start, catalogue or run the application on this desktop then.
   - **No record** (`False`), after step 4's no to 100 % display scaling (`desktop_scaling` in the Setup
     answers: every desktop run is refused), also on a re-run that finds a suite `first-case`: choose the
     control and the opened window's form id from the source as the last bullet says (recorded as
     `first_case_control`), but drive nothing: skip step 6 and go to step 7.
   - **No record**, no `desktop_scaling` recorded, and a suite `first-case` already in `gui-tests/suites` (a
     re-run): the first case is written; say so, drive nothing, and go to step 6.
   - **No record**, and no such suite: choose the control from the source, before anything runs. Pick an
     existing control of the main window that opens a window and changes nothing: an About or Help button
     or menu item (or its translation), by its name in the source. None clear: show 3-4 candidates from the
     source and ask with `AskUserQuestion`. The choice, picked or asked, is the key `first_case_control`,
     written at once with the opened window's form id: a re-run, and step 8 after a restart, use the
     recorded one and neither pick nor ask again. From the source too,
     take the opened window's form id (as for the main window in step 4); a window that `uia` drives gets
     an alias by its title in `[windows]` of
     `deskcheck.toml` first, and a window an in-app adapter cannot name yet (a Win32 dialog, a Qt message box)
     gets a namer in the wiring of step 3 first. Then say first that the test will now drive the application
     on this desktop for a short while, and that the mouse and keyboard belong to it until it is done. Call
     `new-test-case` in its "First case from setup" mode with the main window's form id, the control's id, the
     opened window's form id, and the suite `first-case`: it captures both windows, writes the case, checks
     and runs it on this desktop. After the main window's capture it looks for the chosen control in that
     catalogue; not there, it takes a visible control with the same handler in the source, or asks.
6. **Show it.** Read the first case's newest `report.txt` in the run-output folder; a re-run that finds none
   says first that the application will be driven on this desktop, then runs
   `deskcheck run case <name> --suite first-case`.
   Show the verdict (its `Result:` line), and the `Application:` line, whose `identity:` is what the adapter
   answered to the runner's hello. Open the picture the case's `shot` filed and show it. A failure: show the
   report's `Failures:` block and the picture, and what `new-test-case` reported about its fix attempts. The
   run is on the desktop. A desktop run and a run in the VMs of step 7 are equal: each gives a verdict.
7. **The VM offer.** During a run this machine is busy: the test owns the mouse and keyboard. Deskcheck's
   fleet moves runs into Hyper-V VMs, so the developer keeps working. Say what it takes before asking:
   - time and disk: one to four hours (mostly Windows Update), a Windows evaluation VHD of about 10 GB to
     download, and, the download aside, about 105 GB free on the drive of `%ProgramData%` for a first VM: the
     build needs about 65 GB of it (its patch step stops under 40 GB free, beside a build VM that is about 25
     GB by the seal), the build VM, the golden image and a first VM then keep those 65 GB, and the lanes step
     keeps 40 GB more free; plus 10 GB per further VM; apart from that, turning Hyper-V on stops under 60 GB
     free;
   - Python 3.11 or later in the developer's profile, for the host rule (`golden` installs it);
   - it asks for admin, and enabling Hyper-V may restart the machine;
   - afterwards all GUI work of this machine goes to the VMs (the fleet readiness record).

   Ask with `AskUserQuestion`: set up VMs now, or go on without. Now: go on with step 8. Go on without:
   the setup ends here; say that `/deskcheck:golden` starts the VM part later, and that the files setup
   wrote on the branch are not committed yet. Print the exact command that runs the first test on this
   desktop, with the runner's full path, for a PowerShell window of the developer's own opened in the
   project folder (`&` does not run in cmd or in Claude Code's `!` prompt):
   `& '<runner path>' run suite first-case` (`first-case` is a suite; the case alone is
   `& '<runner path>' run case <name> --suite first-case`, with the case's real name
   from that suite), and say that run commands copied from another project name its suites and cases, not
   these. Say too that desktop runs meet this machine's own settings of the application: an INI section or
   profile setting that changes layout, scaling or menu sizes moves what a case clicks, so pin it in the
   test build's settings as "Pinning settings and machine state" in `lessons-adding-an-application` says
   (the portable-config and UI-language lessons), for the desktop as for a lane.
   After step 4's no to 100 % it ends with no first case: say so, and print no run command.
8. **With VMs.** First read what the exe asks for: doctor's `elevation` line (its
   `requestedExecutionLevel`). `requireAdministrator` (a runner that is not elevated cannot start it: Windows
   error 740): ask once with `AskUserQuestion` (key `gui_user`) whether the lanes' console account becomes an
   administrator for it; a yes writes `"gui_user": "administrator"` into `gui-tests/prerequisites.json`
   (schema 2; a schema-1 file is upgraded first, as step 2 does, since schema 1 refuses the key) before
   `golden` runs. `highestAvailable` writes nothing, unless another project of the same lane group declares
   `administrator`: there it fails with 740 too, so ask the same question (key `gui_user`). Any other level
   writes nothing (the default is `standard`).
   Call `golden` (`/deskcheck:golden`), then `lanes` (`/deskcheck:lanes`); each says what it
   did, and either may stop for a restart or a question, after which this step goes on from where it was.
   `golden` installs Python first, for the host rule, and then asks for a restart of Claude Code, after
   which `/deskcheck:setup` goes on at this step.
   Then, in a VM: a catalogue belongs to the window size and DPI it was captured at, and a VM runs at
   1920x1080, 96 DPI, so capture the main window and the opened window again there, before the run. The
   opened window's catalogue declares the `# path:` step that opens it (the click on the control), as
   `new-test-case` does for a capture on the fleet; the VM's catalogues replace the desktop ones. No first
   case yet (a record from step 5, or no record and no first case after step 4's no to 100 %): call
   `new-test-case` in its "First case from setup" mode first, with step 5's three handover items and a
   fourth, `where: fleet`, which writes the case and the suite `first-case` and captures, checks and runs
   through the fleet in the VM, also with no record yet: the record is written only after this step's run
   passes, below.

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .deskcheck\deskcheck-fleet.ps1 -Arguments 'catalogue <main window form id>'
   powershell -NoProfile -ExecutionPolicy Bypass -File .deskcheck\deskcheck-fleet.ps1 -Arguments 'catalogue <opened window form id>'
   powershell -NoProfile -ExecutionPolicy Bypass -File .deskcheck\deskcheck-fleet.ps1 -Arguments 'run suite first-case' -TimeoutMinutes 120
   ```

   The run's record is the newest `.deskcheck\runs\<run-id>.json` of the git worktree whose `queued_at` is
   not earlier than the second the run started. A failed run (any exit code but 0, or a `Result:` other than
   `PASSED`): no record is written and the desktop stays usable; report what the fleet said (the `Result:`
   line, the `Failures:` block and the screenshots the run brought home) and stop; this step runs again once
   it is fixed. The run passed: say first that from now on all GUI work of this machine goes to the VMs (the
   fleet readiness record), and that one administrator prompt writes the record (unless
   `Invoke-DeskcheckElevated.ps1 -Phase record -Check` answers `elevated` true: Claude Code runs elevated
   already, so say "this runs elevated already, no administrator prompt" instead). Run it before you say
   either (it runs nothing):

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Invoke-DeskcheckElevated.ps1" -Phase record -Check
   ```

   Then:

   <!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Set-DeskcheckFleetRecord.ps1" -Mode Show -FirstRun "<run record>"
   powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Invoke-DeskcheckElevated.ps1" -Phase record -ArgumentsPath "<arguments json>"
   ```

   `<run record>` is the passed run's `.deskcheck\runs\<run-id>.json`. `done`: the record is there with rules
   of its own, in a machine folder with its rules; skip the second. `write` (no record for this lane's group
   yet, or one written before it got rules of its own, or a machine folder whose rules or owner let the
   fleet's account rename it - one set up before 0.1.5; the record phase gives them without writing the
   record's text again): write the
   arguments `{"FirstRun": "<run record>"}` under `%LOCALAPPDATA%\Deskcheck\setup\`
   and run the record phase (`setup.elevation_declined`: nothing
   changed; ask with `AskUserQuestion` whether to ask again or stop). Claude Code itself may refuse that call
   (its auto mode did, as a destructive action): then nothing ran, and Claude does not run that line. Show the
   developer the record phase line with its paths filled in and ask them to run it themselves - as a
   `! <line>` in Claude Code, or in a terminal of their own - and to say when it ended; then run the
   `Set-DeskcheckFleetRecord.ps1 -Mode Show -FirstRun "<run record>"` line above again and read `done`.
   `setup.machine_untrusted` (either script): report the message, nothing changed; the developer does what
   the message says, then runs this step again. Never remove, rename or take over that path yourself: it may
   be another account's fleet.
   Then explain git worktrees: each git worktree of the project can run its tests in its own VM, through
   this checkout's wrapper by its full path from that worktree's folder, so with N lanes, N branches run
   their tests at the same time. Last, say that the files setup wrote on the branch are not committed yet.
