# Wiring the in-app adapter

Step 3 of the setup skill follows one section of this file: the one named by the candidate's `technology`
(from `Get-DeskcheckProjectFacts.ps1`). Each section is drawn from the adapter's own README,
`adapters\<x>\README.md` of the Deskcheck source; read that README when the project does something a section
does not cover.

**The Deskcheck source.** `<source>` is the folder `Install-DeskcheckRunner.ps1 -Mode Show` names in `source`:
the installed release `%LOCALAPPDATA%\Deskcheck\releases\<version>`, or a Deskcheck clone. Its adapters are in
`<source>\adapters`, its .NET adapter packages in `<source>\nuget` (a release; a clone has no `nuget` folder:
there, `build\Build-Release.ps1 -Parts Pack` writes them, or the developer uses the published packages).

## The rules for every technology

1. **A branch first.** Asked before setup's first write (its first recorded answer, in step 1 or step 2), for
   every adapter; the answer is the key `branch` of the Setup answers in `gui-tests/AGENT-NOTES.md`
   (`deskcheck-setup`, `deskcheck-setup-<N>`, another branch it switched to, or `in place`), written as that
   first write. A recorded `branch` skips only the
   question of creating it (setup `SKILL.md`, "Setup answers"): when the current branch is not the recorded
   one (`gui-tests/AGENT-NOTES.md` is not committed and outlives a checkout), the switch question below is
   asked, so nothing is written on another branch. A recorded `in place` creates no branch and asks no
   switch question: setup writes on the current branch. A recorded branch that no longer exists (deleted
   since) is no answer: the create question below is asked again, and its answer replaces the `branch` line.
   Before that question, when the project facts' `deskcheck_toml_branches` is not empty and the project has no
   `deskcheck.toml` here, Deskcheck work already exists on another branch: name those branches to the
   developer before anything starts from zero, and offer, as the first answer of the branch question, to
   go on there (switch to that branch; a remote-tracking one as a local branch that tracks it), recorded
   as `branch`. A listed `deskcheck-setup` (local or remote-tracking) makes this offer and the three-answer
   question below one question, asked once: its switch answer is this offer's go on there, and any other
   listed branch is named in its text. When both a local branch and its remote-tracking branch are listed
   (`deskcheck-setup` and `origin/deskcheck-setup`), name the local one. When `deskcheck_toml_branches` is empty, the project has no
   `deskcheck.toml` here and the clone has a remote (`git remote`), offer `git fetch` once first (the list
   reads only the refs this clone has); after a fetch, read the project facts again and go on with the new
   list. A listed branch that is the current branch's upstream (`git rev-parse --abbrev-ref '@{u}'`,
   e.g. `origin/main` while on `main`) holds work a teammate pushed that this clone has not pulled yet: the
   work is there already, so offer to pull it (`git pull`) and go on in place, not to switch. Run it as
   `git pull --ff-only`, and only in a clean tree (else say so, as for a tree with changes below); a pull that
   does not fast-forward is the developer's to resolve: stop and say so. After the pull, setup goes on in place.
   In a git project whose tree is clean, ask once with
   `AskUserQuestion` whether to create the branch `deskcheck-setup` from HEAD; on a yes, create it and switch to it. Everything setup writes into the
   project from here on goes there: `gui-tests\prerequisites.json`, the wiring, `deskcheck.toml`, the rest of
   `gui-tests\`. A recorded `branch` (a re-run): already on it, go on; else ask whether to switch to it (a
   clean tree) and go on there. Already on a branch `deskcheck-setup` with no recorded `branch`: no question;
   go on there and record `deskcheck-setup` as `branch` (the developer is on it already).
   A branch `deskcheck-setup` already there, not the current one (a local branch, or a remote-tracking one
   such as `origin/deskcheck-setup`) and no recorded `branch`: it may hold other work, so ask with
   `AskUserQuestion` instead of the create question, with three answers: switch to `deskcheck-setup` (a
   remote-tracking one as a local branch that tracks it); create a new branch
   `deskcheck-setup-<N>` from HEAD and switch to it, `<N>` the first number from 2 for which there is no local
   branch and no remote-tracking branch of that name (`git branch -a --list '*deskcheck-setup-*'`), named in
   the answer; or go on in place. The answer is recorded as `branch` (the branch's name, or `in place`).
   A tree whose only changes are untracked files counts as
   clean for this question: a switch to a new branch keeps them; say so. A tree with other changes: say so,
   and ask whether to go on in place. Not a git project: go on in place. Step 3 does not ask again.
2. **Already wired?** Look for the adapter's marks first: its define (`DESKCHECK`) with its unit, include,
   package or module, as each section names them. Found: skip the wiring, say so, and go to the build.
3. **A test build of its own.** The wiring goes into a configuration that only the test build uses: an MSBuild
   configuration `Deskcheck`, a Delphi build configuration `Deskcheck`, or the CMake option `DESKCHECK`.
   Everything it adds is under the `DESKCHECK` define. The `Deskcheck` configuration inherits from the
   configuration the developer really builds with (step 2's base build), never from Release by analogy. A
   release build compiles nothing of the adapter: never touch the release configuration. A Delphi project with
   a code page (its one source is `ansi_code_page` in the default application's table of `deskcheck.toml` -
   `[app]`, or `[apps.<default>]` in a project with `[apps]`, as setup's `SKILL.md` defines it for every key
   of the application's table this file names -, from step 2's `code_page` answer: its sources hold non-ASCII
   text without a byte order mark): the `Deskcheck` configuration gets `DCC_CodePage=<n>`, for builds from the
   IDE, and every build line carries it, taken from `ansi_code_page` in the default application's table when
   the line is composed (setup step 2, "The build": `--codepage:<n>` for dcc32, which never reads the
   `.dproj`; `/p:DCC_CodePage=<n>` for msbuild). Delphi otherwise reads those sources in the code page of
   whatever machine builds it.
4. **Referenced, not copied, where the build allows.** The project reaches the adapter through
   `DESKCHECK_ROOT`, a variable the developer can override, whose default is the installed release folder. The
   project holds no path of this machine but that default, which every developer of the same Deskcheck version
   shares. In MSBuild: `<DESKCHECK_ROOT Condition="'$(DESKCHECK_ROOT)' ==
   ''">$(LOCALAPPDATA)\Deskcheck\releases\<version></DESKCHECK_ROOT>`; in CMake: `set(DESKCHECK_ROOT
   "$ENV{LOCALAPPDATA}/Deskcheck/releases/<version>" CACHE PATH "The Deskcheck source")`; for dcc32, the `-U`
   and `-I` paths on the command line of the test build (a `.cmd` or `.ps1` the project keeps), or the IDE
   environment variable `DESKCHECK_ROOT` used in the `Deskcheck` configuration's search path. A dcc32 line
   names folders only in forms that hold no folder of this machine (`%DESKCHECK_ROOT%`, `%BDS%`,
   `%BDSCOMMONDIR%`, another environment variable); a project whose library path needs this machine's
   folders (DevExpress, JVCL) builds with `msbuild` after `rsvars.bat`, which reads the IDE's library path
   (setup step 2, "The build") from the IDE's `EnvOptions.proj` of this user, which the facts' `toolchain`
   reports as `msbuild_library_path` (false too when the file lacks registry `Search Path` entries:
   `env_options_missing`); when it is false, step 2 says what to do. A clone as the
   source: `DESKCHECK_ROOT` is the clone, set by the developer. **Copied** where the runtime finds files next
   to the application: the Electron module (into the app's resources), the Python package and the Java jar (as
   their sections say).
5. **The diff, then a yes.** Write nothing before the developer has seen it: show the planned change as a diff
   of each existing file and the full text of each new file, ask once with `AskUserQuestion`, and write it
   only on a yes. Then build the test build with the section's own **Build** line and confirm the exe exists.
   A Delphi section's line is composed at that build from setup step 2's recorded choices (`build_tool`,
   `search_path`, the project's Delphi and its `rsvars.bat`) with the section's `Deskcheck` part and the code
   page from `ansi_code_page` in the default application's table; every other section's **Build** line is a
   whole command of its own (a CMake configure with `-DDESKCHECK=ON`, `dotnet build -c Deskcheck`, the
   Electron packaging), never the base build with a part added. A Delphi build runs here only after step 1's
   compiler check passed: its Delphi and its component packages are on this machine. A build that fails: at
   most three fix attempts, each one shown as a diff and asked about; then stop, and show the compiler's
   output.
6. **The `[app]` lines.** `deskcheck init --adapter <adapter>` in step 4 takes the candidate's `adapter`. None
   of the in-app adapters takes a `[windows]` table: they name their windows themselves. The main window's id
   is the one the adapter gives it, as each section says. An exe that needs the files beside it (Qt's DLLs,
   Electron's dist, a dynamic C runtime, a Delphi app's own DLLs) gets `folder = "<its folder>"` in `[app]`
   after `init`: a fleet lane then receives the whole folder, not the exe alone. A .NET build's output folder
   goes along without it. Measured: the Qt proof's first run pushed `QtDemo.exe` alone and failed every case.
   A Delphi exe built with runtime packages (`UsePackages` true in the `.dproj`, or doctor's `exe` line
   naming `.bpl` files) needs every `.bpl` it loads beside it, here and in `[app] folder`. The files to copy are listed, and after a yes they are copied into the exe's folder from
   the compiler's `bin`, `SysWOW64\*NNN.bpl` (the Delphi's own packages, `NNN` its package version) and the
   public `Bpl` folder under `%PUBLIC%\Documents`, where component libraries install theirs; then `doctor`
   runs again. The full list of what is missing is `deskcheck doctor --json`: the `files` array of its `exe`
   check names every file, where the text line shows only the first few.

## delphi-vcl (adapter `http-loopback`)

- **README:** `adapters\delphi-vcl\README.md` in a release; in a clone it is `build\delphi-vcl-README.md` (the
  adapter folder keeps none, on purpose).
- **Marks:** `Deskcheck.Locator` in the `.dpr` `uses`.
- **Configuration:** a build configuration `Deskcheck` (in the `.dproj`, or the test build's dcc32 line) that
  inherits from the configuration the developer builds with (rule 3), defines `DESKCHECK` and adds
  `$(DESKCHECK_ROOT)\adapters\delphi-vcl` to the unit search path (and `optional\<vendor>` for DevExpress,
  VirtualTreeView, SynEdit, Inno Setup notebooks or Scintilla, when the application uses them).
- **Start:** the `.dpr` `uses` lists `Deskcheck.Locator` last, inside `{$IFDEF DESKCHECK}` ... `{$ENDIF}`,
  after any registration unit of the application's own. Its initialization starts the listener when the runner
  sets `DESKCHECK_ENDPOINT`. The same text as the README, "Use it".
- **DevExpress:** `optional\devexpress` on the search path, and exactly one generation define in the
  `Deskcheck` configuration, read from the package names in `DCC_UsePackage`: `DESKCHECK_DX_GEN2009` for the
  2009 generation (names ending in `D<n>`, as `cxGridD14`), `DESKCHECK_DX_GEN25` for 25.1 (names ending in
  `RS<n>`, as `dxCoreRS29`). Only DevExpress build 47 (the 2009 generation) and 25.1 are supported: ask
  which DevExpress version the project uses, and never pick a define from the suffix alone; another
  version: say it is not supported, and ask how to go on. The answer is the key `devexpress_version` of the
  Setup answers in `gui-tests/AGENT-NOTES.md`, written at once, before any stop; a re-run does not ask
  again when that section holds it, or when the `Deskcheck` configuration exists and builds (setup step 2,
  "The build"; its generation define is the answer): say which one it used. The
  `Deskcheck.Locator.DevExpress.*` units go in
  `uses` before `Deskcheck.Locator`, inside the same `{$IFDEF DESKCHECK}`: `.Common` and the family units
  the application uses (`.Grid`, `.Editors`, `.Bars` and the rest the README lists). The other
  `optional\<vendor>` units go there the same way.
- **DPI:** no DPI manifest is needed. An exe that is not per-monitor aware (a Delphi 2010 or other default
  manifest declares no awareness) runs at 100, 125 and 150 % display scaling: the adapter converts its rects to
  the screen's pixels there, and doctor's `dpi` line passes.
- **Ids:** a window's id is the form's `Name`; a control's id is its `Name`.
- **Build:** composed at each build (setup step 2, "The build"): after `rsvars.bat` of the project's Delphi,
  `dcc32 -B --codepage:<n> -DDESKCHECK -U<search path> <app>.dpr` (`<search path>`: the recorded
  `search_path` and the adapter's folders), or `msbuild <app>.dproj /p:Config=Deskcheck /p:DCC_CodePage=<n>`
  (a library path with this machine's folders, rule 4); `<n>` is `ansi_code_page` in the default
  application's table, and the code page part is there whenever the project has one (rule 3). A build with
  runtime packages needs its `.bpl` files beside the exe (rule 6).

## delphi-fmx (adapter `http-loopback`)

- **Marks:** `Deskcheck.Fmx` in the `.dpr` `uses`.
- **Configuration:** as delphi-vcl, with **both** `$(DESKCHECK_ROOT)\adapters\delphi-fmx` and
  `$(DESKCHECK_ROOT)\adapters\delphi-vcl` on the unit search path (the VCL folder holds the shared units).
- **Start:** `{$IFDEF DESKCHECK} , Deskcheck.Fmx {$ENDIF}` as the last entry of the `.dpr` `uses`, the `;`
  after the `{$ENDIF}`:

  ```pascal
  uses
    System.StartUpCopy,
    FMX.Forms,
    MainForm in 'MainForm.pas' {MainForm}
  {$IFDEF DESKCHECK}
    , Deskcheck.Fmx
  {$ENDIF};
  ```
- **DPI:** no DPI manifest is needed, as for delphi-vcl: FMX declares no awareness, and in such a process the
  adapter converts its rects to the screen's pixels at 125 and 150 % (on Windows).
- **Ids:** a window's id is the form's `Name`; give every form and every control a case touches a `Name`.
- **Build:** composed at each build (setup step 2, "The build"): after `rsvars.bat` of the project's Delphi,
  `dcc32 -B --codepage:<n> -DDESKCHECK -U<fmx>;<vcl> <app>.dpr` (with the recorded `search_path`), or
  `msbuild <app>.dproj /p:Config=Deskcheck /p:DCC_CodePage=<n>` (a library path with this machine's folders,
  rule 4); `<n>` is `ansi_code_page` in the default application's table, and the code page part is there
  whenever the project has one (rule 3). A build with runtime packages needs its `.bpl` files beside the
  exe (rule 6).

## wpf (adapter `wpf`) and winforms (adapter `winforms`)

- **Marks:** a `PackageReference` to `Deskcheck.Adapters.Wpf` / `Deskcheck.Adapters.WinForms`.
- **Configuration:** in the application's `.csproj`, the version being the source's version:

  ```xml
  <PropertyGroup>
    <DESKCHECK_ROOT Condition="'$(DESKCHECK_ROOT)' == ''">$(LOCALAPPDATA)\Deskcheck\releases\<version></DESKCHECK_ROOT>
  </PropertyGroup>
  <PropertyGroup Condition="'$(Configuration)' == 'Deskcheck'">
    <DefineConstants>$(DefineConstants);DESKCHECK</DefineConstants>
    <RestoreAdditionalProjectSources>$(RestoreAdditionalProjectSources);$(DESKCHECK_ROOT)\nuget</RestoreAdditionalProjectSources>
  </PropertyGroup>
  <ItemGroup Condition="'$(Configuration)' == 'Deskcheck'">
    <PackageReference Include="Deskcheck.Adapters.WinForms" Version="<version>" />
  </ItemGroup>
  ```

  `Deskcheck.Adapters.Wpf` for WPF. With central package management (`Directory.Packages.props`), the
  reference takes `VersionOverride="<version>"` instead of `Version`. A solution whose configurations are
  listed in the `.sln` gets the `Deskcheck` configuration there too (`dotnet sln` cannot add one: edit the
  `.sln`, mapping the application's project to `Deskcheck` and every other project to `Release`). Optimize as
  `Release` does: the configuration adds `<Optimize>true</Optimize>`. A multi-targeted project
  (`<TargetFrameworks>net48;net8.0-windows</TargetFrameworks>`) wires its .NET 8 or later target only: both
  `Deskcheck` conditions above add `and '$(TargetFramework)' == '<that target>'` (the packages are
  `net8.0-windows` only, and an older target would not restore them), and the build takes `-f <that target>`.
- **Start:** WinForms: in `Main`, after `ApplicationConfiguration.Initialize()` (or after
  `SetCompatibleTextRenderingDefault`), before `Application.Run`:

  ```csharp
  #if DESKCHECK
          Deskcheck.Adapters.WinForms.DeskcheckWinForms.Start();
  #endif
  ```

  WPF: in the `Startup` handler (or `OnStartup` after `base.OnStartup(e)`), before the first window is shown:
  `#if DESKCHECK` / `Deskcheck.Adapters.Wpf.DeskcheckWpf.Start();` / `#endif`. An application whose `App.xaml`
  names a `StartupUri` and has no handler gets an `OnStartup` override in `App.xaml.cs`.
- **DPI:** WinForms: `Application.SetHighDpiMode(HighDpiMode.PerMonitorV2)` or a manifest that declares it;
  WPF: a manifest with `PerMonitorV2`. `deskcheck doctor` checks the manifest.
- **Ids:** WinForms: a form's id is its `Name`, else its class name; a control's id is its `Name`. WPF: a
  window's id is its `x:Name`, else its class; a control's id is its `x:Name` (or
  `AutomationProperties.AutomationId`).
- **Build:** `dotnet build <app>.csproj -c Deskcheck` (the exe is in `bin\Deskcheck\<tfm>\`).
- **Release builds:** restore is shared by all configurations (`obj\project.assets.json`). A Release build
  made with `--no-restore` right after a Deskcheck build reuses the Deskcheck restore and copies the adapter's
  dlls into the Release output; the start call is still compiled out. Build Release with a restore (plain
  `dotnet build -c Release`, as a CI checkout does), and tell the developer when their release script passes
  `--no-restore`.

## win32 (adapter `win32`)

- **Marks:** `deskcheck_win32` (CMake) or `deskcheck/win32.h`.
- **CMake:**

  ```cmake
  option(DESKCHECK "Build the Deskcheck test build (links the in-app adapter)" OFF)
  if(DESKCHECK)
      set(DESKCHECK_ROOT "$ENV{LOCALAPPDATA}/Deskcheck/releases/<version>" CACHE PATH "The Deskcheck source")
      add_subdirectory(${DESKCHECK_ROOT}/adapters/win32 deskcheck_win32)
      target_link_libraries(<app> PRIVATE deskcheck_win32)
      target_compile_definitions(<app> PRIVATE DESKCHECK)
  endif()
  ```

  After the `add_executable` of the application. The test build is `cmake -DDESKCHECK=ON`.
- **A plain `.vcxproj`:** a configuration `Deskcheck` (copied from `Release`) that defines `DESKCHECK`, adds
  `$(DESKCHECK_ROOT)\adapters\win32\include` and `...\src` to the include path, compiles the sources the
  README lists (`adapters\win32\README.md`, "With a plain .vcxproj"), each with
  `Condition="'$(Configuration)'=='Deskcheck'"`, and links `ws2_32.lib`, `user32.lib` and `comctl32.lib`.
- **Start:** on the UI thread after the main window exists (in `WinMain`, after `CreateWindow` of the main
  window, or in `InitInstance`):

  ```cpp
  #ifdef DESKCHECK
  #include <deskcheck/win32.h>
  #endif
  ...
  #ifdef DESKCHECK
      deskcheck::win32::StartResult r = deskcheck::win32::Start();  // NotRequested: started by hand
      if (r != deskcheck::win32::StartResult::Started && r != deskcheck::win32::StartResult::NotRequested)
          MessageBoxW(mainWindow, L"The Deskcheck adapter did not start.", L"<app>", MB_ICONERROR);
  #endif
  ```
- **Ids:** a top-level window's id is its class name, when it is unique and not `#32770`; a dialog needs a
  window namer (`RegisterWindowNamer`, keyed on a control id only that dialog has, never its title). A
  control's id is its control id as decimal text. Register namers for the main window ("Main") and for each
  dialog the first case opens, in the same `#ifdef DESKCHECK` block (`adapters\win32\README.md`, "Name the
  windows and controls").
- **Build:** `cmake -S . -B build-deskcheck -DDESKCHECK=ON` then `cmake --build build-deskcheck --config
  Release`; or `msbuild <app>.vcxproj /p:Configuration=Deskcheck /p:Platform=x64`.

## qt (adapter `qt`)

- **Marks:** `deskcheck_qt` or `deskcheck/qt.h`.
- **CMake:** as win32, with `${DESKCHECK_ROOT}/adapters/qt deskcheck_qt` and `deskcheck_qt` (the Qt library
  compiles the Win32 adapter's shared sources from `adapters\win32` beside it; never link both libraries). Qt
  6 Widgets, MSVC.
- **A Qt `.vcxproj` (Qt VS Tools):** a configuration `Deskcheck` as for win32, with the Qt adapter's sources
  (`adapters\qt\CMakeLists.txt` lists them in `add_library(deskcheck_qt ...)`) and the Win32 shared sources it
  names (`DESKCHECK_WIN32_SRC`), the include paths `adapters\qt\include`, `adapters\qt\src`,
  `adapters\win32\include` and `adapters\win32\src`, and the moc step for the adapter headers that declare
  `Q_OBJECT`.
- **Start:** on the GUI thread after the `QApplication` and the main window exist, and stop before `exec()`
  returns its result:

  ```cpp
  #ifdef DESKCHECK
  #include <deskcheck/qt.h>
  #endif
  ...
  #ifdef DESKCHECK
      deskcheck::qt::StartResult r = deskcheck::qt::Start();
      if (r != deskcheck::qt::StartResult::Started && r != deskcheck::qt::StartResult::NotRequested)
          QMessageBox::critical(&window, "<app>", "The Deskcheck adapter did not start.");
  #endif
      int code = app.exec();
  #ifdef DESKCHECK
      deskcheck::qt::Stop();
  #endif
      return code;
  ```
- **Ids:** a window's and a control's id is its `objectName`: give the main window, each dialog the first case
  opens and each control a case touches an `objectName` (`setObjectName`, or `objectName` in the `.ui` file).
  A window without one (Qt's own `QMessageBox`) gets an id from a window namer,
  `deskcheck::qt::RegisterWindowNamer`, never by its title.
- **Build:** `cmake -S . -B build-deskcheck -DDESKCHECK=ON -DCMAKE_PREFIX_PATH=<Qt kit>` then
  `cmake --build build-deskcheck --config Release`; then lay out a folder a fleet lane can run (it has no Qt
  and no Visual C++ runtime): the exe, the kit's `windeployqt --release --no-compiler-runtime <exe>`, and the
  Visual C++ runtime DLLs (`msvcp140*.dll`, `vcruntime140*.dll` of the Visual Studio's
  `VC\Redist\MSVC\<version>\x64\Microsoft.VC143.CRT`) beside it. `deskcheck.toml` gets `folder` = that folder.

## electron (adapter `electron`)

- **Marks:** a `deskcheck-main.js` shim in the test build's packaging step (or a `require` of `deskcheck` with
  `.start(` in a main process).
- **The test build only.** The application's own files are not changed: JavaScript has no build-time define,
  so a guard in `main.js` would ship in every build. A step of the test build only (the project's packaging
  script under a `Deskcheck` switch, or a `deskcheck-build.ps1` that setup adds and the developer keeps)
  does two things in the packaged copy, after the application's files are in `resources\app`:
  1. **Copied:** the module's runtime files `package.json`, `index.js`, `lib\` and
     `build\Release\deskcheck_native.node` from `<source>\adapters\electron` into `resources\deskcheck\`.
  2. **Start:** a shim `resources\app\deskcheck-main.js` becomes the package's `main` (the copied
     `package.json`'s `main` is rewritten; the project's own stays), and starts the application's main after
     the adapter:

     ```js
     'use strict';
     if (process.env.DESKCHECK_ENDPOINT) {
       try { require(require('path').join(process.resourcesPath, 'deskcheck')).start(); } catch (e) { console.error('deskcheck:', e.message); }
     }
     require('./main.js');
     ```

     When the project's `package.json` says `"type": "module"`, a `.js` file is an ES module and has no
     `require`: write this shim instead (the adapter is CommonJS, so it is loaded through `createRequire`; the
     `await` keeps the application's main running before Electron's `ready`, as without the shim):

     ```js
     import { createRequire } from 'node:module';
     import path from 'node:path';
     if (process.env.DESKCHECK_ENDPOINT) {
       try { createRequire(import.meta.url)(path.join(process.resourcesPath, 'deskcheck')).start(); } catch (e) { console.error('deskcheck:', e.message); }
     }
     await import('./main.js');
     ```

     `./main.js` is the project's `main` (a bundle: `./dist/main.bundle.js`, as Joplin's build does). The runner
     sets `DESKCHECK_ENDPOINT` when it starts the app. A release build packages neither the module nor the shim:
     keep two builds, the test build with both and the release build without them. An `app.asar`: the shim goes into the
     archive with the rest (`asar extract`, add, `asar pack`), or the step packs `resources\app` unpacked.
- **Ids:** windows are named by the adapter (`Main` for the first); elements by `data-deskcheck-id`, the `ids`
  map of `start({ ids })`, or their element `id` (README, "Naming elements"). Give the controls the first case
  touches a `data-deskcheck-id` or an `id`.
- **Build:** the project's own packaging (electron-builder, electron-forge, or a copy of `electron\dist`) into
  a folder with the app exe, then the copy step above. The exe is the packaged app's exe, under a name nothing
  else on a test machine uses: a copy of `electron\dist` renames `electron.exe` (the runner checks that the
  adapter's process is the one it started). `deskcheck.toml` gets `folder` = that folder.

## python and java

As setup step 3 says for `python` (a `python-qt` or `python-tk` candidate) and `java` (a `java-javafx` or
`java-swing` candidate): the package `adapters\python\deskcheck_adapter` and the jar
`adapters\java\deskcheck-java.jar` are taken from `<source>`.
