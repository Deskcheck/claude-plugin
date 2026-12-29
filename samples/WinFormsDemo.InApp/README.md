# WinFormsDemo.InApp

A small Windows Forms application with the Deskcheck WinForms adapter compiled in. It is the WinFormsDemo
application (`..\WinFormsDemo`, the same source) built with `DESKCHECK` defined, so `Program.Main` starts the
in-app adapter and the runner reads each control by its `Name`. Its tests are in `gui-tests\`: cases, steps,
catalogues and two suites, and one case that fails on purpose in `gui-tests\negative-cases\`.

## Try it

You need:

- Windows 10 or 11, with the primary display at 100, 125 or 150 % scaling.
- A .NET SDK 9 or later (`dotnet --list-sdks`) and its .NET Desktop Runtime (`dotnet --list-runtimes` shows a
  `Microsoft.WindowsDesktop.App` line of 9 or later; the application also starts on a later one).
- A Deskcheck release, unpacked: the folder of `deskcheck-<version>.zip`, or the one `/deskcheck:setup` installed
  at `%LOCALAPPDATA%\Deskcheck\releases\<version>`. Below it is `<release>`. Its `samples\` folder holds this
  sample, its `runner\` folder the runner, its `nuget\` folder the adapter package the build takes.
- Your license key, entered once on this PC: `& "<release>\runner\deskcheck.exe" license set <your key>`.
  No key yet: sign up at https://account.deskcheck.pro/signup for the free Community License; the key comes by email.

Copy `<release>\samples` to a folder of your own first (a build writes into the folder; a release `/deskcheck:setup`
installed stays as it was installed), then build the application against the release, in a PowerShell window in
`<your copy>\WinFormsDemo.InApp` (keep the quotes: a path with a space needs them):

```powershell
dotnet build -c Release "-p:DeskcheckReleaseRoot=<release>"
```

The build takes the adapter from `<release>\nuget\` at the version the release's `deskcheck-release.json` names
(setting `DESKCHECK_RELEASE_ROOT` to `<release>` does the same), and writes
`bin\Release\net9.0-windows\WinFormsDemo.exe`, the file `deskcheck.toml` names.

Hands off: a run on this desktop starts the application and drives it with the mouse and the keyboard. Do not
touch either until the run ends, and keep the desktop unlocked.

Run the case that passes, from the same folder:

```powershell
& "<release>\runner\deskcheck.exe" run case type-and-save
```

It types `Ada` into the name box, presses Save and checks the status text. It ends with exit code 0, and the run's
`report.txt` (under `gui-tests\artifacts\type-and-save\`) starts like this:

```text
GUI test harness — run report
Result: PASSED
Application: <...>\bin\Release\net9.0-windows\WinFormsDemo.exe (built <...>, identity: hello ok: winforms <version>, no adapter.build)
Total wall clock: 4.78s (0:00:04)
Display: the primary display at 150 %

Suites:
  (case) — 1 passed, 0 failed, 0 not run
    [Passed] type-and-save — every stated assertion held
```

Then run the case that fails on purpose: the same steps, but it expects a status text the application never shows.

```powershell
& "<release>\runner\deskcheck.exe" run case type-and-save-wrong-text
```

It ends with exit code 1, and its `report.txt` names the check that failed, what it expected, what the window
showed, and a screenshot taken at that moment:

```text
GUI test harness — run report
Result: FAILED
...
Failures:
  suite '(case)' / case 'type-and-save-wrong-text' / step '(assert)': control MainWindow.lblStatus.text — expected 'saved: Grace', found 'saved: Ada' — screenshot: <...>\gui-tests\artifacts\type-and-save-wrong-text\<time>-(case)\FAIL-type-and-save-wrong-text-assert.png
```

Both reports above come from real runs of these two cases (in a Deskcheck fleet VM); the paths, times and the
version are shortened to `<...>`; that VM's display was at 150 %, and yours shows its own scaling.

The whole set: `& "<release>\runner\deskcheck.exe" run suite demo` and `run suite drop`. `run enrolled` runs the
suites the file `gui-tests\enrolment` lists (both) and never the case in `negative-cases\`.

## Licence

This sample, like everything in `samples\`, is under the MIT License: [samples/LICENSE](../LICENSE). The
WinForms adapter the build compiles in is not part of it: its package in `<release>\nuget\` carries its own
licence (the `LICENSE` file inside the package, the same as the Deskcheck release's), and that licence also covers
the adapter inside the built application.
