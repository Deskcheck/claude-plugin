# deskcheck command line

`deskcheck <verb> ...`. The runner finds its project in two searches, each walking up to the first
folder holding `deskcheck.toml`: first from its **own** folder (where `deskcheck.exe` lies), then from the
current folder. A runner kept under the project, e.g. in `.deskcheck/bin` (which `init` git-ignores),
always means that project; a runner unpacked from the release archive anywhere else finds the project you run
it from. If neither search finds one, it refuses and names both folders. The Deskcheck dotnet
tool is this runner (the package's `tools\<tfm>\any` folder, which holds `deskcheck-tool-runner.txt`). Installed
globally (`.dotnet\tools`) or as a local tool or by `dnx` (the NuGet package cache), it searches from the current
folder only and its refusal names that one folder; installed with `--tool-path` into the project (e.g.
`.deskcheck/bin`) or copied elsewhere, it is a runner like any other. `deskcheck --version`,
`deskcheck init` and `deskcheck license set|mark|status` need no project; `init` works in the current folder. The source of truth for the
syntax is the usage line that any usage error prints (`CliApp.UsageText`, `InitCommand.UsageText`).

**Limit:** the search goes up to the drive's root and does not ask who owns the `deskcheck.toml` it finds. On a computer
several people use, another account that may create files in a folder above the start folder (often a data drive's root)
can put a `deskcheck.toml` there, and a runner whose search meets it before your project takes it and the program it
names. The runner's own folder is searched first, so when a `deskcheck.toml` lies in that folder or above it, running
the runner from inside your project does not help. Keep the runner in the project (`.deskcheck/bin`) or use the dotnet
tool from inside the project, and keep both where only accounts you trust may change files.

The other documents this page names (`format-v1.md`, the test file format; `configuration.md`; `database.md`) are in
the `docs` folder of the release archive, beside this page; a name after one of them is a heading or a bold label of it.

Exit codes: **0** done or passed, **1** a refusal or a failed check (the reason is on stderr, one line, no stack
trace), **2** a usage error (the usage line is printed; a word the verb does not take is named on stderr as
`unexpected argument '<word>'`), **3** any other fault, for every verb: the verb gave no verdict (a missing seed
file, a restore the server failed or timed out, an engine that broke), and stderr holds one line naming the verb,
the exception type and its message (`run: InvalidOperationException: <message>`), no stack trace. The fleet reads 3
as no result (70), never as a failed suite.
**4** a license refusal: `run`, `record`, `catalogue`, `check`, `locate` and `conformance` check the license key once when
they start (after their arguments: a usage error is 2 and makes no check; a machine identity that cannot be read is a fault, 3, not a refusal), and when there is no valid license they print the refusal line on stderr and end with 4 before the
application starts, so a CI job tells it from a failed verdict (1) and from a fault (3). On an automation machine (a key
from `DESKCHECK_LICENSE_KEY`, or a machine marked automation) such a verb that ran also ends with one more check that
names the command `license` (never counted as a run) and sends the cases and verdicts it counted: it prints
`license report: sent in <n> ms` (or the reason it was not sent) on stderr, may add up to 4 s after the verdict, and
never changes the exit code. In the last 3 days of a license
the verb prints a warning line on stderr and in `report.txt` and `junit.xml`, and runs as usual. Every other verb
makes no check.
**5** a quota refusal: the license is valid, but its monthly quota of metered runs is used up. The refusal line is on stderr, the
application does not start, and the refused start is not counted:
`license: this license's monthly quota of test runs is used up - <total> of <limit> runs in <month> (UTC); new runs start again on <next month> (UTC); for a bigger plan contact <contact>`.
Every other license refusal keeps 4, and an unreachable service or an answer that does not verify never gives 5. A
fleet run passes 5 through (a suite refused for its quota is reported as `quota-refused`, never as 70 or 71). A start past the
quota's warning threshold that is not refused (it is within the limit, or the licensor has switched the refusal off) runs as
usual and prints one line on stderr and in
`report.txt` and `junit.xml`, like the end-date warning: `license: this is run <n> of <month> (UTC) for this license; new
runs are refused after <limit> - the count starts again on <next month> (UTC)` (when the licensor has switched the refusal off, `the
refusal after <limit> is off` replaces `new runs are refused after <limit>`). The checked verbs `run`, `record`, `catalogue`, `check`,
`locate` and `conformance` send the command they start, with one execution id for the start: when the answer is lost the runner asks
once more with the same id inside its 4 s limit, and the service counts the start once. A runner with the first license check (builds before this release; release 0.1.0 has no license check)
sends no execution id and is refused with 4 (`update Deskcheck`).
The same six verbs take part in the automatic update (`configuration.md`, `[update]`). The check is contract 3 and carries the
version pin that wins for the project (`version_pin`; none when no pin counts, or the update is off), in every check the verb
makes. After the usage check and before the license check the verb takes a run lock in `%LOCALAPPDATA%\Deskcheck\update\locks` and
holds it to its end, however it ends: a switch to another release waits for it, and a run started while a switch is under way
waits for the switch (with no time limit; it says `update: a switch is under way; this run waits for it to end` once), unless it is a run of the runner that switch
replaces (it ends with 1 and one line: start it again after the switch), or unless
the lock that holds the switch back is a gate's or a fleet lease's of a parent process of this run, in which case it goes on under
it. A run lock that cannot be made (a full disk, a folder with no write right) holds nothing: after a second the run goes on
without it and says so on one line. A machine settings file (`license\settings.toml`) that is refused ends the verb with 1 before
the check, so no start is counted. After a check that let the verb go on, on stderr and after the license warning, the run says
what this check's answer names: a release that is ready (`update: <version> is ready; one confirmation: ... update switch`), one
that is held back (a pin, `auto = false`, the route, the application's adapter, an automation machine), a withdrawn runner every
time, the rest once a calendar day; the run also records, for this project, this runner's version (an installed release or the
project's own runner) and, after `run`, the adapter id and version the launched application answered in its hello, in the update
state. `update check: <n> ms` is the time this adds before the verb goes on, without the wait for a switch. The last download
attempt's refusal or failure is said once in the next run (`update: last refused: ...` or `update: last attempt failed: ...`;
`update status` always shows it). The run asks no download host. After the verb ends, or after Ctrl+C, a background worker
(`update fetch --version <version> --statement <sha256>`, a hidden command) starts when the plan says a release is to be
downloaded, no download was tried today, this statement was not refused before and a release is installed; it is started with no
handle of the run, no window and, where the caller's job allows, outside that job. No fault of the update check or
the download changes the verb's exit code or holds it: each is one line. The free verbs take no lock, say nothing and start nothing.

**6** (`run` only) not finished because of the environment: no case failed, and at least one was interrupted by the
environment (the screen was lost, say), so it has no verdict. **7** (`run` only) a wrong build: the application was not
the build the run was asked to test, so no verdict of the run can be trusted. The first that holds decides: 7, then 1 (a
failed case is never hidden behind 6), then 6, then 0. `junit.xml` tells the same apart: a failed case has a `failure`, an
unfinished one an `error` of type `environment` with one `rerunError` per further attempt, a wrong build is an `error` of
type `wrong-build` on a test case named `(build)`, and a case that was interrupted and green when it ran again is passed,
with one `flakyError` per interrupted attempt. The fleet passes 6 and 7 through; over the shards of one gate the same
order holds.

While it runs, `run` says on stdout which case and step run now, and one line as each case ends, before the next one
starts: `case: <case> (suite <suite>)`, then each step indented by two spaces (`  action 2 (Click MainForm.btnSave)`),
then `passed: <case>, <seconds>s`, or `failed: <case>, <seconds>s - <the first failed check>`; a case that gave no
verdict is `not finished: <case>` or `not run: <case>`, with the reason. Every line is a new plain line, on a terminal
too, so a job's log keeps them all. The wording may change: a pipeline reads `run.json` or `junit.xml`, not these lines.

### When the screen is lost

`run` watches its screen on Windows from the first case on: a disconnected session (a dropped remote session, a console
switch), a locked desktop, another resolution than at the start, and a minimised window of the Remote Desktop client. When
the screen is lost during a case, the run waits for it, starts the application again on a restored database and fixture,
and runs the case again; in a suite whose cases share state it first runs the earlier cases again, whose verdicts stay as
they were. The interrupted attempt is named in the three result files and never counts as passed or failed.

Before the case runs again, once the application is closed, the run deletes what the interrupted attempt left in the case's
folder. Its pictures and the files it saved are lost. When something there cannot be deleted, because another program holds it
for one, the case is not run on it: it is not finished. A program that outlives the close of the application can still write
into the folder while the case runs again.

A check that failed before the screen was lost fails the case as usual.
A failure in the last half second or so before the loss was noticed may be the loss's own work, so that case runs again.

A case is run at most three times: after the third interruption it is not finished and the run goes on with the next one.
When the screen does not come back within `[session] screen_wait_minutes` (default 10), the run stops: the case is not
finished, and the cases after it are not run. A run that lost its screen more than once says how often and what to check
on the machine.

The watch does not see a Remote Desktop window that is only covered by another one, since the session still takes input
then, and it does not see a loss while the application is started for the first case. A minimised window is looked for
before each action, while a line waits, and before the verdict, not during one long action and not while a
`run <process>` line runs its program. The screen of an Android device is not watched.

Output: every verb writes stdout and stderr as UTF-8 without a byte-order mark, set once when the runner
starts, so text in any script reaches a console, a pipe or a file as written, but for the characters
named below. In an interactive console window the runner switches the code page to 65001 (UTF-8), and the window keeps it after `deskcheck`
exits. A GitHub Actions job log read through Windows PowerShell in its OEM code page can still show
non-Latin text mangled; the fleet's `console.log` and the run's `report.txt` are the reference.

A line of a run's `report.txt` and `resolved.txt`, and of the console output, is one line, whatever it quotes from the
application: a line break in the quoted text shows as `\n`, a carriage return as `\r`, and every other control character but the tab,
every format character and every line or paragraph separator as `\uXXXX`. A backslash is not doubled, so a path reads as
it is and `\n` can also be a backslash and an `n` in the text; `reads.json` holds the values the assertions read as they
were, secrets masked. The joiners that Persian and some Indic scripts and joined emoji are written with are format
characters too, so they show as `\u200C` and `\u200D`. `--json` output is not changed by this. The report of
`deskcheck conformance` and the values `compare` prints also double a backslash and show a tab as `\t`. The output of
`doctor`, `db`, `license`, `display`, `culture` and `update`, and the license log lines the runner writes to stderr
(`license check: ...`, `license report: ...`, a storage fault), are not escaped.

| Verb | What it does |
| --- | --- |
| `run case <name> [--database <name> \| --suite <suite>]` \| `run suite <name> [--retry N]` \| `run enrolled [--retry N] [--shard K/N]` \| `run regression [--retry N] [--shard K/N]` \| `run list <name> [--retry N] [--shard K/N]`, each also `[--process <name>=<exe>]... [--pace <seconds>] [--build-marker <kind>=<value>]...` | Starts the application, drives the case, suite, every suite of the gate's lists, of the regression list or of the named list (with `--shard K/N`, only part K of N of that list; with `--retry N`, each red suite again up to N times - see below), and writes `report.txt`, `junit.xml` and `run.json` under the run-output folder. A suite runs against the database its `# database:` header names; `run case` takes `--database` (required when the project declares two or more named databases), or `--suite <suite>`: the case then runs alone with that suite's starting state (its fixture, user and database; a case the suite does not list is refused; in a shared-state suite the members before it do not run). A `messages` file that does not parse is refused (exit 1, `<file>:<line>: expected ...`) before the machine configuration is read and before the application starts. An application still running after the run closed it (a `(shutdown)` failure), or a `[registry]` restore or an `[app_folders]` put-back that failed or was left to the next run, is a run error: the report says `Result: FAILED`, `junit.xml` carries it as a failing testcase of a `(run)` suite (named `(shutdown)`, `(registry)` or `(app folders)`; a registry and a folders restore that both failed are two run errors; a failed sign-in stays its case's failure), and the exit is 1 even when every case passed. An application that ends before its main window is shown, or whose loader error box (a missing DLL or package, a bad image) appears while the Runner waits, is refused at once, not at the deadline: `app hung or gone: the application (pid <n>) exited before <window> was shown - exit code <NTSTATUS name>; Windows said: "<the box's text>"` (for a box that holds the process: `the Windows loader stopped the application (pid <n>) before <window> was shown`), and the case run folder gets `FAIL-launch.png`. The application is started without the `SEM_FAILCRITICALERRORS` error-mode flag (in `run`, `catalogue`, `check` and `conformance`), so the loader shows its box even when the Runner was started from a shell that sets it; the Runner's other error-mode flags stay with the application. While another process with the exe's file name runs in the Runner's Windows session, no loader box is read, closed or blamed on the launch (a box names only the exe's file name, so it may be that process's): the start waits on, and a refusal at the deadline says `a loader box of <exe> is up but was not read: it may belong to the other process of <exe> that runs` instead of the hint to raise `startup_timeout_s`. An application that is still alive but never answers `hello` within `startup_timeout_s` is refused as `the application is alive (pid <n>) but not answering: no answer within <n> s - the application's top-level windows: <class> "<caption>" (enabled|disabled), ...`, and when an enabled dialog box (`#32770`) stands in front of a disabled window, or is among the application's enabled windows (alone, or beside or under a stay-on-top splash) while the binding is sure that neither it nor any other window is the main or start window (a dialog-based application's own main dialog is no box; a binding that asks the adapter cannot tell while the adapter does not answer, and such a box is quoted), `- the application shows a box before it answers: "<the box's text, first 300 characters>"` instead of the hint to raise `[app] startup_timeout_s`; the screenshot is taken before the application is put down, with its windows on top (the box first), so `FAIL-launch.png` shows what stood in the way. The Runner picks the application's loopback port free when the run is composed and the application binds it at its start; when another program took the port in between, a start that never answered `hello`, answered it with another identity, or ended is refused naming that program: `... - port <n> is taken by <process> (pid <n>), not by the application: another program took it after the runner picked it - run again` (instead of the hint to raise `startup_timeout_s`); a holder with the application's own process name is named as `port <n> is held by another <process> process (pid <n>), not the launched one: an earlier start of the application that has not closed, or a process the application started`; only a listener on 127.0.0.1 itself counts (one on every address leaves that bind free); on Android the failed `adb forward` names it the same way. Once `hello` has answered and the application is alive, the deadline's refusal says `the application is alive (pid <n>) and hello answered, but <window> was not shown`. `launch: <main_window> shown (pid <n>)` is printed when the adapter says `[app] main_window` is shown (the window is shown, which does not mean the application has finished loading: a control it enables after a load is waited for with `wait <Form>.<control> enabled`, `format-v1.md`); the one exception is an enabled dialog box among the application's windows, whether it stands in front of or behind a stay-on-top splash and whether the windows beside it are disabled or not, while no visible top-level window of the process is the main window (a Delphi VCL form counts as shown before its `OnShow` runs, and a box its `OnShow` opens leaves a splash enabled; a binding that cannot tell for a window counts it as the main window): seen at two polls running in a row, the start is refused at once, quoting the box, rather than at the deadline. A box the interruption allow-list names (a class entry, or a `message:` entry whose message the box shows) is not that stop: the start goes on, and the case's window wait answers the box as it answers one mid-case. The adapter's word stands in every other case, so a main window embedded in another form (with no box up), or shown after `startup_timeout_s` (the adapter having said ok within it), is still waited for through the case's window wait. A project with `[app] ansi_code_page` is refused before the application starts when the machine's ANSI code page differs, with the remedy (`configuration.md`, Project rules in `[app]`, `[session]` and `[layout]`). |
| `record <case-path> --attach [--app <name>]` | Records a new case from your input in an application you started yourself. At a display scaling other than 100 % a click's `@ dx,dy` offset is written in 100 % pixels, as a run reads it (`format-v1.md`, Actions). A display a run would refuse (a primary display at a scaling other than 100, 125 or 150 %) is refused before it attaches. |
| `catalogue <Form> [--mode <name>] [--by-name] [--attach] [--database <name>] [--app <name>]` | Captures a window's controls into `<Form>.catalog` (owned, or `--attach` to the running application). The file must hold its header first (`# catalogue:` and `# window:`, `format-v1.md`); without it the capture is refused and writes nothing. A control that no name can set apart is left out and listed as `skipped (ambiguous): <chain>`; id-less controls whose caption cannot be a name (holding a quote, a control character or a broken character; never for its script) are counted on one `skipped:` line, and controls with neither an id nor a caption on another, by role (`skipped: <n> control(s) with neither an id nor a caption (button 32, combo 1)`; groups and texts are not counted). A re-capture lists each entry it renamed as `renamed: <old> to <new>` and each entry it no longer found as `no longer found: <name>`, then the cases that use those names as `cases affected: <case>, ...`. With an adapter that declares `menus` (DIP 1.2), each named menu item becomes a `<id>  menu` line after the control lines; an id two items (or an item and a control) carry is left out with `warning: menu item <id> is not catalogued: <n> items and controls of <Form> carry that id`, and an adapter without `menus` writes no menu lines and says `warning: the adapter has no menus operation - menu lines not written`. None of these changes the exit code. When an entry was renamed or no longer found and the committed cases and steps cannot be read to name the cases it strands, the capture is refused before it writes anything (`<Form>: expected a readable committed case/step tree, to name the cases the removed entries strand (<entries>; <cause>)`): fix the named file and capture again. A capture that removed nothing does not read them. Each control line ends with the control's role word (`button`, `grid`, `menuItem`, ...); a bar item gets a `menu` line and one control line per link (`<item>@<container>`), a link not on screen written `unplaced` (`format-v1.md`, Catalogues). A declaration with `# addressed: by-name` needs `--by-name`: without it the capture is refused before it reads the form (`<file>:4: expected the capture to pass --by-name: ...`, line 5 in a file with a `# scale:` line), never written without the line. An owned capture first replays the declaration's path (with its fixture); that replay holds every other catalogue on the path to its `# window:` size, but not the one being captured, so a catalogue captured at another size (another machine, a lane) is re-captured and its new file has the live size. A form with several captured modes keeps the check for every mode, as its size is what tells which mode the path opened: re-capture such a mode from a declaration with the live size and no entries. At a display scaling other than 100 % the capture writes that scaling's set (`scale-<n>/<Form>.catalog`, in the target's folder when the target's 100 % file of the form is there, `format-v1.md`, Scaling); the first capture there, with no declaration of its own yet, takes the 100 % declaration's `# mode:`, `# addressed:`, `# fixture:` and `# path:` lines and writes them with `# scale: <n>`, so no header is written by hand; each control of the 100 % set it did not find there is listed as `not found at this scaling (the 100 % set has it): <name>`, then the cases that use those names as `cases affected: <case>, ...`; when the committed cases and steps cannot be read to name them, the capture still writes its file and says `warning: could not name the cases that use <names> (not found at this scaling): <cause>` (it replaces nothing). |
| `check <Form> [--database <name>] [--app <name>]` | Compares a committed catalogue with the live window: confirmed, no longer found, not checked, stale, visibility drift, renamed ([check output](#check-output)); a line with a role word is also compared by role. It replays the catalogue's path as `catalogue` does, which does not hold the catalogue checked to its size when it is its form's only catalogue; for such a catalogue a live window at another size than its `# window:` is reported as `window size mismatch: catalogue <WxH>, live <WxH>`, with the `catalogue` line that captures it again here. A run, `locate`, and the path replay of `catalogue` and `check` (for every catalogue on the path but the one captured or checked) hold a catalogue to its `# window:` size exactly, with no tolerance: as another Windows version, display scaling or font can change the window's size, the refusal says to capture a catalogue from another system again where the tests run and names that `catalogue` line (with `--app <name>` for a form of an application other than the default one; for a mode of a form with several modes, from its declaration with the live size and no entries). A live size that another mode of the form records means the path opened that mode: the refusal names the modes and advises no capture. With two or more named databases, `--database` says which one the application starts with (`catalogue` too, unless attached). |
| `locate <Form> <Control> [--margin <n>] [--step <n>] [--database <name>] [--app <name>]` | Establishes the catalogue's declared state as `check` does, then asks the identity adapter's `locate` which control answers at a grid of points across the catalogued control and past its edges ([locate output](#locate-output)). An instrument, not a gate: exit 0 whenever the sweep ran. |
| `prepare [--capture-fixture <name> \| --backup-to <path>] [--database <name>]` | Restores the reserved database from its seed, or backs it up as a named fixture. `--backup-to <path>` (an absolute path, never together with `--capture-fixture`) backs the reserved database up as it is, for the fleet's seed catalogue build; on a Firebird server the path must end in `.nbk`. Needs a `[database]` or `[databases.<name>]` blocks; with named databases and no `--database` it prepares each one in file order, printing `prepare: <name>` before each. |
| `approve <run-dir> <case> <label>` | Promotes the picture a run's `look <label>` filed to that case's committed baseline. The picture goes into the set of the scaling the run's report names in its header (`Display: ... at 150 %`; none is 100 %), whatever the display where `approve` runs (`scale-<n>/<case>/<label>.png`, in the target's folder when the target's 100 % picture of that label is there, `format-v1.md`, Scaling); a scaling other than 100, 125 or 150 % there is refused, naming the line. Without a report the display where it runs decides; an Android target's baselines are always the 100 % set, and no display is read for it. A label the case's own `look <label> print ...` line names (a rendered page of a printout) goes into the 100 % set too, whatever the report says, and no display is read. A picture of another scaling written with no `.mask` beside it while the 100 % picture has one prints `note: the 100 % picture is masked by <mask>, and <picture> has no .mask - mask this scaling's picture too if the same area changes`. |
| `config --resolved --json` | Prints the resolved configuration as JSON; a secret shows only as set, and `sources` lists the keys an environment variable overrode (`configuration.md`). |
| `fixture-backups` | Prints, one per line, sorted and each once, the `# backup:` file of every fixture in the tests folder's `fixtures` folder (`gui-tests/fixtures` by default) that the runner accepts - the backups a run can restore. A fixture it refuses or cannot read names nothing and is reported on stderr as `skipped <path>: <why>`. Reads files only (no machine configuration, no database); exit 0, any argument is a usage error (2). The fleet asks it which machine-local backups to push to a guest. |
| `compare <run-a> <run-b> [--page <file.html>] [--labels <file.toml>]` | Lines up what two runs read: every case writes `reads.json` beside its `report.txt` (schema `deskcheck.reads/1`: the suite, the case, its outcome and each assertion's subject, expected clause, whether it held and the value it read, held or not; a credential in one of these texts is masked as `***`, as in `report.txt`, and every secret a sign-in step of the run typed as `••••`), and `compare` reads every `reads.json` under each folder (a fleet `run-...` evidence folder, or any folder that holds one run of each case; a local artifacts folder keeps every run and is refused once a case ran twice (also through `--retry`), as is a run in which two cases of one suite share a name, and a run sharded over lanes or spread over features leaves one folder per lane and feature). It prints one line per read whose value or held state differs (`<suite> / <case>: <subject> (<expected>) '<a>' -> '<b>'`, with `\\`, `\n`, `\r`, `\t` and `\uXXXX` for a backslash, control and format characters, line and paragraph separators and every space but U+0020; when the first characters two values differ in are not both printable ASCII other than a space, the line names that place (in UTF-16 units) and both code points), per read or case only one run has and per changed outcome, per read that is the same in both runs but holds a masked value (it is `not comparable`: the mask can hide a difference, also in text beside the secret), then a summary line. Reads are matched by suite, case, subject, expected clause and their order among equal pairs. Exit 0: every case both runs hold read something and every read is the same; 1: something differs, a read is not comparable, a case both runs hold read nothing in either (named, and counted as differing), or a folder is not there, holds no `reads.json`, holds two runs of one case, two cases of one name in one suite or a file it cannot open or read; 2: usage. Like the other verbs it runs inside a project. It reads only what the assertions read: a value no assertion asks for is not compared. `--page` also writes the runs side by side as one HTML page, picture by picture ([the compare page](#the-compare-page)). |
| `lint [<path>...]` | Reads every catalogue, fixture, step, case and suite and the `messages` file with the run's own readers, on the host (or only the files and folders named; cases and suites still resolve against the committed catalogues and steps), and resolves every case and suite against the committed catalogues and steps (the catalogues of `[app] target`; only a target the project accepts is read as another target's folder and checked for one catalogue per name, any other subfolder of `catalogues/` gets a note and is not read, and a flat catalogue that a target file replaces is still read). It also asks the run's own host-side refusals of a resolved case: a `dismiss` or `answer` name against the committed `messages` registry, a `# start-window:` against the catalogues, and, when the committed `deskcheck.toml` sets `[session] signin` / `signin_as`, a `# start-window:` case with no `sign-in` line and no `exits` last action (the run would leave the next case on the sign-in window), or, when it sets neither, a `sign-in` line. Prints one `<file>:<line>: expected <why>` per finding (every refusal of every file, and every comment line that begins like a declaration), one `warning: <file>: <what>` per catalogue entry no capture wrote (`# captured-entries:`, `format-v1.md`) and per case that shares its `# case:` name or its file name with another case of its tree (a warning does not fail lint), then `lint: <n> files read, <m> findings` (and `, <k> warnings` when there are any) and a line naming what it does not check: what a run decides on the machine (whether the message in front is the one a `dismiss` or `answer` names, dialog fixtures, check ids against `[checks]`, the enrolment and regression lists, the database and its values, which users a plugin's application sign-in signs in). `${folders.<key>}` is expanded from `[folders]`; `${database.<key>}`, `${today}`, `${user}` and `${date:<yyyy-mm-dd>}` are left as written (a `${date:...}` that is no date written yyyy-mm-dd is a finding), and a `${user}` is a finding when the committed project sets neither `[session] signin` nor `signin_as` and names no plugin. Reads `deskcheck.toml` only, never `deskcheck.local.toml` or a `DESKCHECK_*` variable; a named folder that holds no artifact is a finding. Loads no plugin and runs none of the project's code, so a tree nobody vouches for (a pull request) can be linted: in a project that names a plugin, a control property that is no core property is taken as written (it may be one of the plugin's) and a line `control properties not checked: <names> (...)` names them; in a project that names none it is a finding. Reads files only; exit 0 with no finding, 1 with any, an option is a usage error (2). Run it before the first fleet run of a new case. |
| `license set <key> [--automation]` \| `license mark (--automation\|--person)` \| `license status [--json]` | Free verbs: the gate makes no check before them, and they need no project (they answer from any folder, before the project search); `set`, `mark` and `status` each make the one check they exist for, never a refusal of the verb itself by the gate. `set` trims the key, checks it once with the license service and stores it for this machine (under `%ProgramData%\Deskcheck`) only when the license is valid; a refusal stores nothing and ends with 4, a key that cannot be stored ends with 3. `--automation` marks the machine an automation machine; `DESKCHECK_LICENSE_KEY`, when set, wins over the entered key and warns on stderr. A runner from before the license check refuses to start when `DESKCHECK_LICENSE_KEY` is set (`expected DESKCHECK_<SECTION>_<KEY> naming a scalar key of deskcheck.toml`, exit 1): where such a runner still runs, enter the key with `license set` instead, or unset the variable for its runs. `mark` sets or clears that mark for the entered key and checks once so the service lists the machine; the mark is kept even when the check is refused (4); a mark that cannot be stored ends with 3, and with no entered key (the key only in `DESKCHECK_LICENSE_KEY`) `mark` says to enter one and ends with 4. `status` makes one check and shows the license (kind - `Beta Tester`, `Subscription`, `Community` and the other kinds in LICENSE's words; the JSON keeps the code such as `beta_tester` -, licensee, term, state, last check, machine kind, where the key came from); with no answer from the service it shows the last accepted answer and says the service could not be reached. Exit 0 when the license is valid, else 4. `status --json` prints one object, schema `deskcheck.license-status/2`: `schema`, `key_from` (`environment`, `machine` or null), `state` (`valid`, a refusal such as `ended` or `revoked`, `no_key`, `unreachable`, `answer_not_verified`), `warning_period`, `answer_from` (`service`, `last_known` or null), `checked_at`, `license` (kind, licensee, organisation, start_date, end_date, automation, or null), `quota` and `service`. After the lines above, `status` shows one quota line when the license is valid: `quota:         950 runs this month (UTC), past the warning threshold of 800; new runs are refused after 1100; the count starts again on 2027-01-01` (below the threshold the part after the comma reads `; warning from <n>`; the part `; new runs are refused after <limit>` shows only while the licensor has the refusal on); with no answer from the service the line comes from the last accepted answer and carries its date: `quota: 950 runs in 2026-12 (UTC), as of 2026-12-18 09:00:00 UTC (last known)`. A key that is not valid shows no quota line. `quota` is the answer's quota block (`month`, `total`, `warning_threshold`, `refusal_limit`, `refusal_on`, `next_month`), or null when the answer has none or there is no answer. What each check sends and what the service records: [license-check-data.md](license-check-data.md); the terms of each license kind: LICENSE and the [subscription terms](subscription-terms.md). |
| `update status [--project <folder>] [--json]` | Free verb: shows the installed version, the offer for the switch (`ready`, `installed_for_another_project` - its folder is proven to hold that release, so nothing is downloaded - or `not_downloaded`, with the command that confirms it), what holds the offer back (`held_by`: `off`, `pin`, `pin_not_allowed`, `route`, `adapter`, `automation` or `failed_here`), whether the last answer says the installed version is withdrawn, and the last refusal. It reads the update state, the license answer already stored and the release statement the background download keeps (its signature checked again against the hash the answer names; with a missing or damaged one the adapter range is not known, and an installed release is not proven, so its offer is `ready` or `not_downloaded`); it sends nothing, and it changes and creates no file. `--project` names another project's folder, from any current folder; `installed` is then the version of that project's own runner (`.deskcheck/bin`), else the one its last run recorded, else this runner's. `withdrawn` and a pin are told only from an answer that was asked about the installed version and that pin. `--json` prints one object, schema `deskcheck.update-status/1`: `schema`, `installed`, `offer` (`version`, `state`, `adapter_checked`, `command`, or null), `held_by`, `withdrawn`, `open_switch` (a switch of the project that is not closed: `from`, `to`, `state` - `waits_for_first_run`, `marked_for_rollback`, `unfinished` or `unreadable` - or null), `last` (`at`, `what`, `version`, `reason`, or null); `command` is a PowerShell line, with the path quoted when it needs it. The text names a way back that is not made yet and a switch that is not finished, with the command that goes back. Exit 0; 1 when the folder named holds no `deskcheck.toml`; 2 for a wrong command line. |
| `update switch [--project <folder>] [--to <version>] [--json]` | The one confirmation of an update: moves the project to the release the license service names (the newest, or the pinned one; `--to` must name it), by the setup scripts of the release the project runs now. Runs only from an installed release's runner (else `update.route`, naming the command to run), and not with `auto = false` (`update.off`), in CI, in a fleet lane or with no interactive session (`update.no_person`). It makes one license check first (`update`, no start counted; exit 4 when the key is refused or the service is unreachable) and asks and writes nothing before it. Without a ready release it downloads one (one line says so); a release already installed for another project is not downloaded again when its folder records (`installed-from.sha256`) the archive that the kept, signed release statement names. With no kept statement, or with any other record, the release is downloaded unless it is ready, and it replaces the folder unless the folder records that very archive; when the download host does not answer, the switch is refused (`update.download_failed`) and nothing moves. A runner cannot replace the release folder it runs from: started from such a folder, the switch is refused (`update.route`) and names the command to run instead. The adapter range of the release is checked against the adapter the project recorded (`update.adapter_out_of_range`). It takes the switch lock, waits for runs of other processes and says so once; refuses inside a run or lease that started it. Then it checks the project (`doctor --json`), moves the release folder, the project's runner, the adapter copies and the plugin in order, checks again, and puts every part back (`update.health_check_failed`, the release is marked failed here) when a check passed before and fails after; a part that cannot move puts the moved ones back (`update.part_not_moved`, the release stays ready). A check that failed before and still fails does not go back. Nor does the `session` check, which fails when the PC was locked or the Remote Desktop window minimised meanwhile: the switch stays, and the output shows the check with what to do. The first run on the new release then checks the adapter: when it does not connect, or is outside the range of adapters the release works with, though the last run on the release before connected, that run ends with exit 1 and `update.adapter_not_connected`, names the update as the cause, and the project goes back after it (its runner and adapter copies; the plugin too when no other project runs the new release). The release is then not offered to this project again. When that way back was not made (the process ended), the next run starts it, says so and ends with 1: start it again when it has ended (a run goes on when the project's runner is on the earlier release already); `update status` names it. Output: lines `update: <text>` on stderr, the result lines on stdout; `--json` prints only one object on stdout, schema `deskcheck.update-result/1`: `schema`, `from`, `to`, `result` (`switched`, `rolled_back`, `unchanged`), `code`, `changed_files`, `kept_copies` (`path`, `base`, `risks`), `restart_claude_code`. Exit 0 switched; 1 refused (including `update.nothing_to_switch`) or put back; 2 usage; 3 fault; 4 license refused. |
| `update rollback [--project <folder>] [--to <version>] [--json]` | Goes back to the release the project came from, or with `--to` to an earlier one that is on the disk. Asks the license service nothing and downloads nothing; `auto = false`, a pin, CI, a fleet lane and a session without a person do not refuse it. Runs only from an installed release's runner (else `update.route`, naming the command to run). Without `--to` and with no earlier switch known it takes the highest earlier release on the disk. A release that is not there is refused with how to install it by hand (`update.release_not_on_disk`), one that is not earlier with `update.nothing_to_switch`. Waits for runs of other processes as `update switch` does, then puts back the project's runner, the untouched adapter copies (an edited one stays), and the plugin when no other project runs the newer release or a later one; the newer release stays installed. A part that cannot go back is named with its command, or, when the scripts for it are gone, with how their release comes back (`update.part_not_moved`). When the switch record cannot be written (a full disk, say), nothing is put back, and the line names the record's file and the reason: clear the cause and run it again. It marks no release as failed, and no first run is judged after it. Output as for `update switch`, with `result` `rolled_back`. Exit 0 back; 1 refused or a part not moved; 2 usage; 3 fault. |
| `db adopt [--database <name>]` | Marks the reserved database as the harness's (human only, once). Needs a database; with two or more named databases, `--database` says which. Refused with redirected input, `CI` or `CLAUDECODE` set; the refusal names the line to type in a terminal window of your own (`& '<runner path>' db adopt` in PowerShell). |
| `db check --json` | Checks every database the project declares as its first use checks it - the engine its provider names, the local keys (instance, seed - and the seed as the engine's reset reads it, e.g. a Firebird `.fdb` seed only for a server on this machine), the login and its `DESKCHECK_DB_PASSWORD_<LOGIN>` variable, the reserved name (with the machine's `reserved_suffix`), the instance as the engine reads it, the `app_args` placeholders and the Windows service a `service` key names (a literal name) - with nothing opened, started, created or written. `app_args` is checked as if the run passed the database arguments (as `--database-args` does), so a placeholder a run without them would never expand is still named. Prints JSON: `format` (1), `databases` (each checked, `[database]` or `[databases.<name>]`), `problems` (each `database`, `place`, `expected`, `message` - the refusal the first use would make) and `servers`, the servers of the databases without a problem (`provider`, `instance`, `host` and `port` when the engine reads them, `key` - `<engine>@<host>:<port>`, or `<engine>@<instance>` for an engine read as an instance or a folder; every loopback address, `localhost`, `.`, `(local)` and the machine's own names (NetBIOS, DNS and fully qualified) are one host, `localhost` -, `local`, `databases`, and `services`: each service a database's own `service` key names, with that database). Exit 0 with no problem, 1 with one, 2 for a usage error, 3 when the runner itself failed (no JSON); a project without a database prints empty lists. The fleet runs it in the guest before a run and repairs the servers it names after the restore. |
| `doctor [--json]` | Checks the configuration, the session, the application and the database, one line per check. The `session` line fails in session 0, on a locked or secure desktop, in a disconnected session, and in a Remote Desktop session in which Windows refuses to read the pointer or put it where it already is (`fail session: session <n> takes no input - Windows refused the pointer (error <code>: <text>); it is a Remote Desktop session, most likely with its client window minimized or disconnected`; asked only when the runner's desktop is the input desktop), with the remedy to keep the window open or to set the DWORD `RemoteDesktop_SuppressWhenMinimized` = 2 under `HKCU\Software\Microsoft\Terminal Server Client` on the client machine and reconnect; in a console session the same refusal is a `warn` (an elevated window in front of a runner that is not elevated also refuses it, and passes). `run`, an owned `catalogue` and `record` refuse the Remote Desktop session (`interactive desktop`, `found input refused`) before the application starts; a window minimized after that is not caught there: a key or a mouse event (a move, a click, a drag, a wheel notch) that Windows refuses mid-run ends the case as crashed and ends its suite, as any crash does (`the case crashed: Windows refused the key (<error>): ...`, or `the pointer`), saying the session takes no input or an elevated window is in front (over Remote Desktop with the remedy above) and what Windows showed at that moment (`at the refusal: input desktop 'Default', the runner's desktop 'Default', session Active, in front <exe> (pid <n>, elevated), the runner not elevated`; a reading Windows refuses says `not readable`, and no window in front says `in front no window`), followed by `- so <cause>` when those facts point to one: the lock or the secure desktop (an input desktop other than `Default`, or none readable), a session that is not connected, the runner's thread on another desktop than the input desktop, or an elevated window in front of a runner that is not elevated; in an `answer` line or an Explorer drop the line fails with that text. The `dpi` line reads the primary display and names its scaling (`ok dpi: 150 % scaling`): it fails when the primary display is not at 100, 125 or 150 % (`run`, `catalogue` and `check` refuse then), or its session signed in at another scaling than the display's, and warns when another monitor is at another scaling and the application is not per-monitor DPI aware by its manifest; it also fails when the display cannot be read. The `exe` line walks the exe's imports, and those of every file it loads, recursively (an import name that is a path, also a relative one, a device such as `COM1`, or ends in a dot or a space is not looked for: the line warns and names it (`not looked for: <name> (needed by <file>)`); a name with a character that no file name can have, such as `?`, is missing, with the remedy to set `[app] ansi_code_page`; a name without an extension is looked for with `.dll` added, as Windows does; one walk takes up at most 8192 different names; searched in the loader's order: the exe's own folder, the subfolders beside the exe that hold a `*.manifest` - app-local side-by-side assemblies -, `[app] folder`, the system folders, `[app] working_dir` (the current directory, after the system folders as with SafeDllSearchMode), then PATH; for a 32-bit exe a PATH entry under `System32` is the same folder under `SysWOW64`): it fails when a file the exe needs to start is missing (`fail exe: <exe> cannot start: N files it loads are missing - <name> (needed by <file>), ...`, at most 10 listed, then `and N more`), naming the redistributable runtime when the file is one (`MSVCR80.dll (the VC++ 2005 runtime, needed by <exe>)`), with the remedy to put the files beside the exe (a Delphi build with runtime packages needs its `.bpl` files) or install the runtime; a file missing only through delay-imports is loaded when used, so the line only warns (`warn exe: ... delay-loaded, not found: ... - loaded only when used`, remedy: put the file beside the exe if the application uses the part that loads it); a file found only through this machine's PATH (a folder outside the Windows folder, whose subfolders such as `System32\Wbem` are the system's) warns too, naming where (`warn exe: <exe>; found only on this machine's PATH: <name> (<path>, needed by <file>) - a lane has no such PATH`, remedy: put the file beside the exe or in `[app] folder`); so does a Delphi runtime package (`rtl140.bpl`) found only in a system folder, where the Delphi installed on this machine put it and a lane, which has no Delphi, does not have it (`Delphi runtime packages found only in this machine's system folder: ...`, remedy: copy them beside the exe or into `[app] folder`); another file of a system folder is the system's. An `embedded-instance` and an `embedded-seed` line, one each per embedded database, check `deskcheck.toml`'s own `instance` (a relative one; a full path gives no `embedded-instance` line) and `seed` - a lane reads no project-root local file or environment of this machine, and an embedded block takes nothing from any machine file (`%ProgramData%\Deskcheck\deskcheck.local.toml`, shared by every project on the machine) - against what a lane receives (`database.md`, An embedded Firebird database, Location): `ok` when a lane has the instance's folder and the seed file, `warn` otherwise, naming what a lane receives (the first prepare on a lane would refuse), when `deskcheck.toml` has no `instance` or `seed` - a named block, or one this machine gives an `instance` or `seed_path` from the project-root local file or a `DESKCHECK_*` variable: a `[database]` with neither from the project fails at the `config` line instead, naming `deskcheck.toml`'s key and the ignored machine-file `instance` if there is one (the `instance` remedy says to write it there, a path inside `[app] folder` relative to it, and leaves this machine's own: a project-root local file's full path, as setup writes it, stays), and when the fleet refuses every run of the project (its reasons: `database.md`, An embedded Firebird database, Location), naming the reason on every line it gives. An `embedded-sql` line, one per embedded database, reads the project's suites and cases (files only, as `lint` does): `fail` when a case on that database has an `assert sql` or a `sql` line (its own or an included step's) or its suite a `# fixture:` - each fails when it runs, since the runner opens no connection to an embedded database - naming each such `file:line` (the first five, then how many more), with the remedy: a Firebird server, as a block without `embedded = true` (`database.md`, An embedded Firebird database, Doctor), and for a fixture with a captured backup (`# backup:`), which a Firebird server restores neither, its `prepare sql` and `verify sql` lines instead; `ok` when none has one; a suite that does not resolve and a file that cannot be read are named (`; not read: ...`), and the line is `warn` when it found nothing else. The cases on a database are those of the suites whose `# database:` names it, and for the default database (no header) the cases no suite lists too. The `codepage` line (only with `[app] ansi_code_page`) is `ok` when the machine's ANSI code page is the one the application needs, else `fail` with `Set-WinSystemLocale <culture> as administrator, then restart Windows`. A project with `[app] loads` (files the application loads or reads at run time; an entry ending in `/` is a folder's whole tree, `configuration.md`) has a `loads` line after the `exe` line (the imports of each PE file among them are looked up in the exe's search folders only, as Windows does not search a loaded file's own folder): `fail loads: <pattern> matches no file`, or `... N files they load are missing - <name> (needed by <file>)`; `<file> is not received by a lane (outside [app] folder and every [fleet] push tree)` a plan the fleet refuses, and `what a lane receives was not checked: <reason>` (the project's case folders or dialog-fixtures declarations could not be read) are `warn`, and `fail` only on a machine with a fleet readiness record (`%ProgramData%\Deskcheck\fleet-readiness.json`); `ok loads: N files the application loads or reads at run time (<patterns>)` otherwise. When the `exe` line cut its list at 10 names it has `- the full list: deskcheck doctor --json`. `doctor --json` prints every check as one JSON object, `{"checks": [{"status", "name", "message", "remedy"}, ...]}`, with the same exit codes as plain `doctor`; the `exe` check and the `loads` checks also have `files`, one entry for EVERY file they found a problem with: `name`, `needed_by` (the files that import it), `kind` (`missing`, `delay_loaded`, `found_on_path`, `delphi_package_in_system_folder`, `not_looked_for`, or, on a `loads` check, `not_received`), `where` (the path, when the file was found: `found_on_path` and `delphi_package_in_system_folder`, and for `not_received` the file's own path) and `redistributable` (e.g. `VC++ 2005`, when known). `files` is absent (not an empty list) on a check that did not walk files, and on a `loads` check whose walk could not run it lists only the `not_received` files, or is absent. An `elevation` line, one per application whose exe is there, reads the `requestedExecutionLevel` of the exe's manifest (the one inside the exe, or the file `<exe>.manifest` beside it when there is none inside): `warn` for `requireAdministrator` when the runner is not elevated (the start fails with Windows error 740) and for `highestAvailable` when the user is an administrator and the runner is not elevated, `warn` for a level in another spelling and for a manifest whose XML breaks (Windows may refuse the start with error 14001), `ok` otherwise; it never fails, and its remedy names the ways to give the rights (a runner started from a PowerShell window opened with **Run as administrator**, `"gui_user": "administrator"` on the fleet, `install.md`, or on a GitLab CI guest `prepare-gui-guest.ps1 -Part Runner -Elevated`). A start that Windows refuses with 740 is a refusal of the case naming that remedy (`<exe>: expected an elevated runner (Windows error 740): ...`), and a `[processes]` line that cannot start for it is not started, with the same remedy. The `memory` line, right after `session`, names the free and the installed memory (`2.9 GB free of 15.9 GB`) and warns below 2 GB free, which a run needs for the application, the runner and Claude Code, and when Windows refuses the reading; it never fails. `run`, an owned `catalogue`, `check`, `locate`, `conformance` and `record` write `warning: memory: ... - close programs you do not need` at their start and go on, also for an Android target, whose emulator shares this machine's memory; they say nothing when the reading fails, and `catalogue --attach` does not check. Inside a lane VM, which the fleet starts the runner in with `DC_LANE=1`, a lane's memory grows on demand, so those verbs read no memory and write no warning, and doctor's line is `ok memory: skipped - a lane VM's memory grows on demand`. |
| `display [--json]` | Lists the connected displays, one line each, primary first, then left to right: `1  \\.\DISPLAY1  Generic PnP Monitor  2560x1440 at 0,0  100 %  primary` (`--json`: an array of `index`, `device`, `name`, `x`, `y`, `width`, `height`, `scaling`, `primary`). Read-only: a run, `catalogue`, `check` and `record` use the primary display, and nothing chooses another. The fleet reads the primary's `scaling` from `--json` to check a lane's scaling before a run. |
| `culture [--json]` | Prints the regional format of the session the runner runs in (its user default culture), one line: `uk-UA  dd.MM.yyyy  HH:mm:ss  ,` (name, short date, long time, decimal separator; `--json`: one object with `name`, `shortDate`, `longTime`, `decimalSeparator` and `uiLanguage`, the session's display language). Read-only. The fleet runs it in the guest's console session to check a lane group's `regional_format` and `display_language`. Any other argument prints the usage and exits 2. |
| `conformance [--database <name>]` | Runs the adapter conformance checks against the application and writes a report. With two or more named databases, `--database` says which one the application starts with. |
| `init --exe <path> --main-window <id> [--adapter uia\|http-loopback\|wpf\|winforms\|win32\|qt\|python\|java] [--process <name>]` | Scaffolds a new project in the current folder: `deskcheck.toml`, the `gui-tests` folders and the `.gitignore` lines. Refuses when a `deskcheck.toml` is already there. `http-loopback` serves both Delphi adapters, VCL and FMX (`adapters/delphi-fmx`); FMX has no value of its own. |
| `--help`, `-h` | Alone or on any verb (`deskcheck db --help`): prints the usage line on stdout and exits 0 (`init --help` prints `init`'s own). Like `--version` it needs no project. A verb given wrong arguments still prints the usage with exit 2. |
| `--version` | Prints `deskcheck <version>` (for example `deskcheck 0.1.0`) and exits 0. Alone on the command line, not a verb: it needs no project and loads no plugin, so it answers from any folder. The number is the `Version` in `Directory.Build.props`, the framework's one version (the fleet module repeats it); two builds of one version differ, so the fleet also compares a build id and a version check alone does not prove two folders hold the same build. |

`--app <name>` names the application `record`, `catalogue`, `check` and `locate` act on in a project
with several (`configuration.md`, `[apps]` - several applications in one project); without it they act on
the default application. `catalogue`, `check` and `locate` find a form's catalogue where the run loads it - the
default application's in the project's `catalogues/` or its own `gui_tests` folder (a new one goes into the project's),
another application's in its own `gui_tests` folder - and replay its path with the project's steps and then that
application's own. They reach another application as a case does: the default application starts, closes, and the
named one starts before the catalogue's path. `--app` on any of the four verbs naming another application without a
`gui_tests` folder is refused (exit 1, `--app: expected an application with a gui_tests folder of its own ...`): its
forms would belong to the default application. A form the acting application's folders do not catalogue in that
mode, and another application owns - in any mode: one its own folder catalogues, or one of the project's folder when
the default application is not the one acting - is refused for the application acting (exit 1, `<Form>: expected a form of [apps.<acting>] - [apps.<owner>] catalogues it: name it with
--app <owner>`). Attached (`--attach`), the named application's running process is used. `record --attach --app <name>`
records the lines in that application only: add `close <default>` and `start <name>` above them, as a case reaches
it. A name the project does not declare is refused (exit 1, `--app: expected --app <name> naming one of the
project's applications: ...`); `--app` on any other verb, or twice, is a usage error (exit 2). `--app` and
`--database` stand last, in either order. `approve` takes no `--app`: the run files a mark beside a picture taken
with another application in front, and `approve` follows it. `prepare` refuses while any application of the project
runs, and `doctor` checks every application's exe (`exe <name>`).

`--process <name>=<exe>` on a `run` verb starts another exe for the declared `[processes.<name>]` in this run only -
the same case once with the old connector and once with the new one, with no change to `deskcheck.toml`. Repeatable,
one per process. A relative `<exe>` is taken from the current folder, not from the project, and made absolute;
`{exe_dir}` follows it, while `args`, `env`, `working_dir`, `timeout_s` and `result` stay as declared. The report's
Processes line names the exe the run started (the full path; it does not mark it as given by `--process`).
A name the project does not declare, a file that does not exist or a path with `{` or `}` is refused before the application starts (exit 1, `--process <name>=<exe>: expected ...`); the option on any
other verb, a pair with no `=` or an empty side, or one name twice is a usage error (exit 2). It is not `init
--process <name>`, which names the process of a new project. On the fleet, `deskcheck-fleet.ps1 -Process
<name>=<exe>` pushes the exe's folder to the lane and passes the guest path (`fleet/README.md`).

`--pace <seconds>` on a `run` verb waits that long before every action line and every group of assertions, so a
person watching the application, or a screen recording, can follow the run: a number from `0.1` to `10` (a decimal
point, `1.5`, never a comma), given once. The report's `Action timings by verb` leave the waits out; a case's time and the run's
include them. The option on any other verb, a value outside that range or the option
twice is a usage error (exit 2). It is for showing a run, not for a gate: a case that passes only paced waits on a
time it does not own (`wait <Form>.<control> enabled`, `format-v1.md`).

`--build-marker <kind>=<value>` on a `run` verb names the build to test, once per kind: `commit=3f2a9c1` (at least 7
characters; the beginning of a commit is enough on either side), `branch=develop` (the exact text) or `version=5.12` (compared
by its numbers, a missing part read as 0). The run reads the marker file of the build folder
(`[build]` in `configuration.md`) before the first case. When the file is missing, does not
parse, lacks the kind, holds another value or is older than the start file, no case runs and the exit is 7; the report,
the console and `run.json` name the expected and the found value. Another kind, an empty value, a shorter commit, a version
that is not numbers, a kind named twice, or a project without a `[build]` table is refused before anything starts (exit 2).
Without the option no marker is checked, and the report says so.

## Updating Deskcheck

Deskcheck updates itself when a person confirms it. A run learns the newest release from the license check it makes
anyway, downloads it in the background after it ended (at most one download a day), and from then on every run and
every Claude Code session start names it. One confirmation, `/deskcheck:update` in Claude Code or the printed `update
switch` command, moves the project's runner, the adapter copies, the fleet module and the plugin together. The update
installs only an archive that carries Deskcheck's release signature, and an automation machine downloads nothing by itself.

- **Turn it off, or stay on a version:** `[update]` in `deskcheck.toml`, or in the machine's settings
  (`configuration.md`, `[update]`). A run then still names a newer release, once a day.
- **Go back:** `update rollback`, or `/deskcheck:update rollback`.
- **The dotnet tool and the PowerShell Gallery module** are not updated this way: the run names their own commands
  (`install.md`, "Updating").
- **What happened:** `update status` shows the last switch, way back, refusal or failure; `update.log` in
  `%LOCALAPPDATA%\Deskcheck\update` has one line for each.

A refusal is one line, `update: <code>: <reason>`, and the same code stands in `code` with `--json`:

| Code | What it means | What to do |
| --- | --- | --- |
| `update.nothing_to_switch` | The project runs the newest release it may take, or the one named failed here before. | Nothing; a later release is offered when there is one. |
| `update.not_allowed` | The version of `--to`, of the pin or of the release that was ready is not one the license service names for this machine. | Leave `--to` out, or change the pin. |
| `update.off` | `auto = false` in the project's or the machine's `[update]`. | Take the setting out, or update by hand (`install.md`, "Updating"). |
| `update.route` | The runner that was started is not an installed release's: the project's own, the dotnet tool's, a build in a clone, or an archive unpacked by hand. Or `update switch` was started from the folder of the very release it has to replace. | Run the command the line names. |
| `update.no_person` | `update switch` in CI, in a fleet lane or in a session nobody can interact with. | Confirm it in a session of your own on that machine. |
| `update.adapter_out_of_range` | The release does not work with the adapter version in your application. | Build the application with the adapter of the new release, run it once, then switch. |
| `update.not_the_licensors_release` | The download's signature, version or content is not the one the license service named. Nothing was installed. | Do not install that file by hand; report it to security@deskcheck.pro. |
| `update.download_failed` | The download host or the disk stopped the download. | Run `update switch` again, or wait: a later run tries again on another day. |
| `update.part_not_moved` | A part could not be moved, or not be put back, or the setup scripts that do it are not on this machine; the line names the part, or the release whose scripts are missing. | Do what the line says. When every part is back, the release stays ready and `update switch` can be run again. |
| `update.health_check_failed` | A `doctor` check that passed before the switch fails after it (the `session` check does not count: a locked PC or a minimised Remote Desktop window fails it). The project is back on the release before. | Read the check the line names. This release is not offered on this machine again. |
| `update.adapter_not_connected` | In the first run after the switch the adapter did not connect, or is outside the release's range. The run ends with 1, and the project goes back. | Start the run again when the way back has ended. This release is not offered to the project again. |
| `update.release_not_on_disk` | `update rollback` to a release that is not installed. | Install that release by hand, as the line says. |

## The compare page

`compare <run-a> <run-b> --page <file.html>` prints the same lines and gives the same exit code as without `--page`,
and also writes one HTML file, also when the runs differ. The file stands alone, to mail or to archive: the pictures
are embedded, the CSS is inline, and there is no script, link or font. It is written whole or not at all. It shows
only what the `reads.json` files hold, with credentials masked (also those of a file an older runner wrote raw), and
the pictures, which are embedded as they were taken. A read that is the same in both runs but holds a masked value says
"not comparable: a masked value can hide a difference"; a mask the application itself shows (`**** 1234`) is compared
like any value. So are two masks the file does not mark: the `****` the runner put for a secret in the copy of a `run`
line's result file, and a `••••` in a file an older runner wrote. The credential rule goes by the name before the value,
so a query on a column such as `MustChangePwd` or `Token` is masked too and is never the same. The secret a sign-in step
typed is masked when the run writes the file, so a file an older runner wrote can still show one, and it differs from a
masked one: run the older side again.

- The header names both run folders, the date of each run's oldest case (from the case folder's name) and the exe
  each process ran in each run.
- Then, per suite and case, the outcome in each run and one pair per `shot` picture, in the order the case takes
  them, then the pair `(end)`. A pair shows the picture of each run side by side (one under the other on a narrow
  screen; a "not filed" box for a picture that is missing) and the reads made after the shot before it and up to
  this one, with both values and whether each held. `(end)` holds the reads no `shot` follows and has no
  pictures, so a run without `shot` lines puts all its reads there. A pair is named by the shot's stem: its label,
  and for a label used again in the case `form-2`, `form-3` (the png is `<case>-form.png`, `<case>-form-2.png`; the
  stem is the shot's part of that name, not the file name).
- Each pair has a mark:
  - **same**: both runs have the case with the same outcome, every read of the pair lines up with the same value
    and held state, none of them with a masked value, and both runs filed the picture (`(end)`: at least one read). A case that read nothing in either
    run has no **same** pair: its shot pairs are not same, and it has an `(end)` pair, as compare's text lines count
    it as differing. A case that stopped at a failed group has reads tagged with a shot it never took, so that pair
    has no pictures and is never **same**, even where compare's text lines print no difference;
  - **fixed** or **works differently**: the pair differs, and the labels file has a label for its suite, case and
    shot with this pair's difference and the state `fixed` or `different`; the label's note is shown. A label's
    `shot` must match the pair's stem letter case and all (`Form` labels no pair `form`);
  - **not labelled**: the pair differs and has no label, or its label was given for another difference (the page
    says "label is for an older difference"). The page prints the `[[label]]` block to paste into the labels file.

A pair differs when a read is only in one run, a value or held state differs, a read is not comparable, a picture is only in one run, the
outcome changed or only one run has the case. Its difference is a `sha256:` hash of the pair's reads (subject,
expected clause, and the value and held state in each run), of which run filed the picture and of both outcomes; run
A comes first, so swapping the runs gives another hash. The pictures' pixels are not compared and are not in the hash,
and neither is what a mask hides: a label stays on a pair when only that changes.

The labels come from `compare-labels.toml` in the tests folder of the project in the current folder
(`configuration.md`, `gui-tests/compare-labels.toml`), or from the file `--labels <file.toml>` names. The project's
own file that is not there labels nothing; a file `--labels` names must be there. The file is read before anything is
printed: a `--labels` file that is not there or is a folder, a file that cannot be read, and one that does not parse
or breaks its rules (an unknown key, a state other than `fixed` or `different`, two labels for one pair) is refused
with exit 1 naming the path, and nothing is written. `--labels` without `--page`, an unknown or repeated flag (a
repeated one prints `--page given twice` or `--labels given twice`), a flag without a value, or a page whose folder
does not exist is a usage error (exit 2). A run folder, page or labels file whose name starts with `--` is read as a
flag: write it `.\--name`. A page that cannot be written (a
folder of that name, no right to write) is refused after the lines with exit 1, naming `--page`.

A read in which the runner masked something carries `"masked": true` in `reads.json`. For the page the file carries three
more optional fields; the schema stays `deskcheck.reads/1`:

- `shot` on a read: `{"label": ..., "file": ...}`, the label as the case writes it and, in `file`, the shot's stem
  (`form`, `form-2`). No field for a read of `(end)`.
- `pictures` on the case: `[{"label": ..., "file": ..., "stem": ...}]`, each picture a `shot` filed, in order, with
  the png's name in the case's run folder (`<case>-form-2.png`) and the shot's stem (`form-2`), which pairs it with
  its reads. A `shot` whose picture was not filed is not listed; a picture without `stem` is shown in no pair.
- `processes` on the case: `[{"name": ..., "exe": ...}]`, each `run` line's process and the exe it started.

A field is written only when it holds something, so a file is byte for byte as before for a case without shots or
processes and with nothing masked, and a file of an older run still compares (all its reads fall into `(end)`). The
text lines of `compare` do not use these fields.

## Check output

`check <Form>` prints one line per catalogue entry, then one summary line:

```
<Form>: <c> confirmed, <n> no longer found, <x> not checked, <s> stale, <v> visibility drift, <r> renamed
```

An entry is `renamed to <new>` when no live control answers to its name and its catalogued rectangle
matches exactly one live control that no other entry claims; `<new>` is that control's name, quotes
included (`MainWindow.pnlA/btnOk: renamed to "Save"/btnOk`). With zero or two or more candidates the
entry is `no longer found`, and so is an entry with an empty rectangle (zero width or height) or one
whose candidate's name another live control also has. A renamed entry is counted only in `renamed`, and like `no longer found` it
names the cases that use the old name: `(affects: <case>, ...)`. The `renamed` count is the last one, so
a parser of the first five keeps working.

A catalogue line that ends with a role word (`button`, `grid`, `menuItem`, ...) is also compared by role. An entry
whose live role differs from its catalogued role is `stale`, with the reason in the line:
`<Form>.<entry>: stale — role <live> differs from catalogued <role>`. It counts in `stale`, so the check exits 1.
A line without a role word is not compared by role, so a catalogue written before the role word keeps its answers.
An entry written `unplaced` (a DevExpress bar item's control entry with no place on screen at capture) has no
rectangle to compare: it is `confirmed` when the adapter lists it, on screen or not, and `no longer found` when it
does not.

The check exits **0** only when `no longer found`, `not checked`, `stale` and `renamed` are all 0;
`visibility drift` may be any number. A gate that calls a check clean must read all four counts.

A menu line is checked by its id against the adapter's `menus` operation, never by a rectangle:
`<Form> menu item <id>: confirmed` or `no longer found (affects: ...)`, counted with the controls and never
renamed. A named menu item the adapter answers that the catalogue lacks is listed as
`<Form> menu item <id>: new - not in the catalogue` (informational, like a new control). Against an adapter
without `menus`, the menu lines are `not checked` and the check says `menu lines not checked: the adapter has
no menus operation`.

## Lines that need a DIP 1.10 capability

After the adapter's `hello` and before the first line, `run` refuses a case whose lines need a capability the
adapter does not report: a list-view item target (`item["..."]`, DIP 1.14 `locateItem`), a grid cell or header
target (`locateCell`), a `view[...]` segment (`content.view`), `checked[C]` (`content.checkedColumns`),
`recordCount` (`content.recordCount`), `searching` or `search` (DIP 1.16 `content.incSearch`), a bar item
(`menus.barItem` or `listControls.barItems`), a catalogued `live` entry (`listControls.live`, DIP 1.13). The
refusal names the case, the line and the adapter, for example `<case>:<line>: acting on a grid cell needs an
adapter that can locate cells (DIP 1.10 locateCell); <adapter id> <version> does not`. The lines themselves are in
`format-v1.md`, Grid cells and headers and List-view items. A `menu
<Form> <Item>` line that names a bar item fails when the run reaches it: `<Item> is a bar item: it has no command
to post, click it instead`.

## Locate output

`locate <Form> <Control>` reads `<Form>.catalog` (a variant file too: `locate MainForm.compact btnSave`),
establishes its declared state (seed, `# fixture:`, `# path:`) exactly as `check` does, and asks DIP `locate` at
every point of the control's rectangle grown by `--margin` pixels (default 8) on each side, every `--step` pixels
(default 4). The control's centre is always asked, whatever the step: it is the point an action aims at. A point is
window-relative, as in a catalogue; the screen point asked adds the window origin the run engine takes an action's
origin from. Then it closes the application, also when the declared path does not hold.

```
  228,47 -> EditForm.pnlButtons (TPanel)
  232,47 -> (nothing there)
EditForm.btnSave: 0 of 121 point(s) answered EditForm.btnSave - EditForm.pnlButtons 117, (nothing there) 4
```

One line per point, then the tally: how many points answered the control, out of how many, then each answer with
its count (commonest first, ties by name). An answer counts as the control by the rule the action guard confirms an
action with (a path or caption name matches the answer's chain). A point without a control says why: `(nothing
there)`, `(no answer)`, `(timed out)`, `(adapter error)` or `(protocol failure)`.

Exit **0** whenever the sweep ran, also when the control never answered: the sweep measured what it was asked.
Exit **1** for a refusal (no such catalogue or control, a menu entry, a step below 1 or a negative margin, a path
that does not hold, a form not on screen), **2** for a usage error. Like `check`, it starts the application: run
it in a fleet VM.

## More than one window matches

A form embedded in another form (a page of a page control, a panel) can be shown more than once while the user sees
one copy: a page control that leaves its other pages visible keeps their copies visible behind the page in front. Of
two or more matching windows, the one that no visible sibling window covers whole, at any level between it and its
top-level window, is the form; the Delphi VCL adapter picks the same copy. A top-level window is never covered
this way, and a window that is only partly covered still counts. The rects are compared as far as the parent's client
area shows them, so a page behind that is larger than the page in front is still covered; a see-through sibling
(`WS_EX_TRANSPARENT`, `WS_EX_LAYERED`) covers nothing. An MDI document is a child window of the MDI client, so of two
documents of one form, one wholly over the other, the one on top is the form. The rule needs every window to have
said which window it is: beside one that did not, two matches are refused as two.

The Delphi VCL adapter finds a form by its name, the Runner its window by its window class (`T<id>`, or `FMT<id>` for
an FMX form): visible windows with an area, top-level windows first. So before it picks, the adapter lists those
windows with the same Win32 reads, and it picks only when its shown copies with an area are exactly those windows at
the moment it looks (a tab switch before the Runner's next look can still change the copy in front).
Other shapes with two shown copies stay `ambiguous_form` as before, for example two copies of one name but of two
classes, a top-level copy beside an embedded one, or a copy the VCL calls shown in a window hidden through Win32 (a
form hidden to the tray). While a copy of `fmItems` is shown, any other window the Runner finds for `fmItems` refuses it
too, and the refusal says what that window is and its window class: a form of class `TfmItems` under another name
(`form fmItems is shown, and so is form fmItemsArchive (window class TfmItems)`; give such forms classes of their own),
a copy of `fmItems` that the VCL does not call shown while Windows shows its window (`... and so is a copy of it the
VCL does not call shown (form fmItems_1, window class TfmItems)`), a named control of that class (`... and so is control
<name> (window class TfmItems)`), or a window that no named form or control of the application's VCL owns (`... and so
is a window (window class TfmItems)`). A copy whose window has no area is left out, as the Runner leaves it out.

When a window id still matches more than one live window, the refusal names the window it looked for:
`form {formName} (window {description})`. The description depends on the adapter:

- UIA, a window found by its AutomationId (no alias matches its title): `AutomationId <id>`.
- UIA, a `[windows]` alias: the title, as in `form Options (window alias of title "My Application - Options")`.
- The Delphi VCL and FMX adapters (`http-loopback`): the window class, `class T<id> or FMT<id>` (a VCL form is class `T<id>`, an FMX form `FMT<id>`). The id of a repeated VCL form that Delphi renamed `<id>_<n>` is still `<id>`.
- The in-app WPF adapter: the window id the adapter gave, as in `window id OptionsDialog (asked of the in-app WPF adapter)`.

## A window is not found

A window that is not found has no `form ... (window ...)` text; each command words that case in its own way. When
the window id is a UIA `[windows]` alias, the two failures that name the window add what was looked for, so a
title that does not match is easy to see:

- `window 'Options' (alias of title "My Application - Options") did not appear within 30s`
- `form Options (alias of title "My Application - Options") is not open (open: MainWindow)`

A window found by its AutomationId, and every VCL form, keeps the plain wording without the added text.

## Running on the Android emulator

With `[app] target = "android-emulator"` (or `DESKCHECK_APP_TARGET=android-emulator` for one command), `run`,
`catalogue`, `approve` and `conformance` drive the application on a headless Android emulator instead of a Windows
process. The project names the APK (`[app] apk`, `package`, optional `activity`) and the machine names its tools in
`deskcheck.local.toml` `[android]` (`configuration.md`); the virtual device is made once with the
Android SDK's own tools (`avdmanager`, or Android Studio's Device Manager): a phone on the
`system-images;android-31;google_apis;x86_64` image, the only one that runs a Delphi APK, named
`deskcheck_fmx_api31` or as `[android] avd` says.

```
set DESKCHECK_APP_TARGET=android-emulator
deskcheck run suite fmxdemo
```

What the run does:

- **The emulator.** It reuses a running emulator of the configured AVD, else boots one on the next free console port
  (5554-5584) with `-no-window -no-audio -no-boot-anim -gpu swiftshader_indirect -no-snapshot` and waits up to 180 s
  for `sys.boot_completed` (a reused one that is still booting is waited for the same way); a new device's first boot can take about 170 s, so boot it once by hand if that limit
  refuses. No window opens on the desktop, and the emulator's output goes to
  `%LOCALAPPDATA%\Deskcheck\android-<avd>.emulator.log`, beside the lease holder file, never to the Runner's console.
  At the end it stops an emulator it booted and leaves one it found (`conformance` keeps the one its first launch booted
  for its second launch and stops it at the verb's end). A Runner killed mid-run (Ctrl+C, a crash) leaves the emulator
  it booted running; the next run reuses it and does not stop it, so stop it yourself with `adb -s <serial> emu kill`.
  An emulator of another AVD is never reused, driven or stopped.
- **The lease.** One run at a time owns an AVD: the machine-wide named mutex `Global\Deskcheck-Android-<avd>` plus a
  holder file with the pid. A second run waits up to 10 minutes, then is refused naming the holder. A boot also holds
  `Global\Deskcheck-Android-boot` from choosing its port until the emulator there answers the configured AVD (`emu avd
  name`), so two runs of different AVDs never take one port; a port that answers another AVD is refused naming it, and
  that emulator is never stopped. The two waits add up: a run may wait up to 10 minutes for the AVD's lease and then
  up to 10 minutes more for the boot lock (normally held for seconds, while another run's emulator first answers). A
  lock that another user's run, or a run elevated differently, created may deny this run access: that is refused
  naming the lock.
- **The application.** `adb install -r -t <apk>`, `am force-stop`, then `am start` with the string extras
  `DESKCHECK_ENDPOINT` (`http://127.0.0.1:8123`, the port the listener binds inside the device), `DESKCHECK_NONCE` and
  `DESKCHECK_ARGS` (the start arguments joined by U+001F). The Runner reaches the adapter through `adb forward
  --no-rebind tcp:<free host port> tcp:8123` and sends `Host: 127.0.0.1:8123`, the device's port, since the listener
  refuses any other Host. At the end it removes its own forward only, never `--remove-all`.
- **Input** is `adb shell input`: taps, a long press (800 ms), a double tap (two taps 100 ms apart), a drag, a wheel
  notch as a swipe, text through `input text`, and the keys of format v1 (`format-v1.md`, The `only` marker). Text
  holding a non-ASCII character or `%s`, and a wheel with a modifier, are refused when the case is read
  (`format-v1.md`, The `only` marker); one known only at run time fails that action before anything is sent,
  and the run goes on.
- **Native dialogs** (the message boxes of FMX's default dialog, the combo list, the date picker) are not FMX forms;
  the Runner reads the one in front with `adb exec-out uiautomator dump /dev/tty` (about 2 s a read) and presses its
  buttons by role. A `messages` entry for such a box uses class `android.app.AlertDialog` and buttons from left to
  right. A native dialog has no default button.
- **`look`** cuts the control's rect out of one `adb exec-out screencap -p`, a PNG of the rect's size.
- **A death** of the application during a case fails it at once, naming the saved logcat (`android-logcat` in the tests folder's
  `artifacts`); a case never waits out a timeout on a process that is gone.

Each Windows-only or Android-only line of a shared case is marked with `only <target>` (`format-v1.md`, The `only` marker).

## Starting a project

From the project folder, with the runner unpacked anywhere (on `PATH`, or called by its full path):

```
deskcheck init --exe bin/MyApp.exe --main-window MainWindow
deskcheck doctor
(write gui-tests/catalogues/MainWindow.catalog with the two lines below, start the application, then:)
deskcheck catalogue MainWindow --attach
```

The capture fills in a catalogue whose header is written; without the file it is refused. The header of the main
window's catalogue is two lines; the size can be any, the capture records the live window's size (at another display
scaling in `scale-<n>/MainWindow.catalog`, with this file as its header):

```
# catalogue: MainWindow
# window: 800x600
```

A copy of the runner kept under the project, in `.deskcheck/bin` (which `init` git-ignores), works the
same way and always means that project: `.deskcheck/bin/deskcheck doctor`. The test files are
described in format v1 (`format-v1.md`).

To use `run enrolled`, list suite names, one per line, in `gui-tests/enrolment`. `run regression`
reads a second list in the same format, `gui-tests/regression` (header `# regression`), for suites
kept out of the gate. `run list <name>` runs any other list of the tests tree in the same format, the file
`gui-tests/<name>` headed `# <name>` (a name is letters, digits, `-` and `_`): a pack kept out of the gate.

The gate is the enrolment unless `[deskcheck] gate_lists` (see `configuration.md`) names more lists:
`run enrolled` then runs them in order, each suite once (letter case does not count), where its first list names it, and refuses (exit 1) when
one of their files is missing.

`--shard K/N` (last on the line, 1 <= K <= N) runs part K of N of the list, so N fleet lanes can run one list
side by side (the fleet's `Invoke-DeskcheckGate.ps1` starts them). The unit is the suite, never a case: a suite
boundary re-establishes the starting state, so suites are independent, and the cases of one suite stay together on
one lane. The split puts the longest suite first into the part with the least expected time so far, by the seconds
in `gui-tests/suite-seconds` (one `<suite> <seconds>` line per suite, `#` comments; the fleet's
`Update-DeskcheckSuiteSeconds.ps1` writes it from a report). A suite missing from that file weighs 17 s plus 7 s a
case; without the file every suite weighs so. Every suite lands in exactly one part, and the parts keep the list's
order. A part with no suite (more parts than suites) runs nothing and exits 0. A malformed `--shard`, or `--shard`
after `case` or `suite`, is a usage error (exit 2); a malformed `suite-seconds` line refuses the run (exit 1).

A red suite does not stop the run: the next suite starts from its own starting state. A failed case fails alone
(the application is restarted and the next case runs; in a shared-state suite the later members are not run). A
case that crashes, a fresh preparation that faults, a restart after a failed case that fails, and a suite whose
starting state cannot be established (the database is not reset, the fixture is refused, the window does not
appear, the user does not sign in) each end only their suite; its later cases are reported not run. Two suites in
a row whose starting state the machine cannot establish (the database is not reset, the application does not
start or its window does not appear) end the run: every later case is reported not run, naming both suites. A
refused fixture or user is the suite's own fault and does not count toward that; at the run's opening it ends only
the first suite too, when the run has several (the next suite then opens the run). A fault of the machine at the
run's opening (the database is not reset, the window does not appear) still ends the run, every case not run.

`--retry N` (0 to 3, default 0; anywhere after `suite <name>`, `enrolled`, `regression` or `list <name>`, not after
`case`) runs each suite that ended red - a case failed or not run - once more after the whole list, whole, from its
own starting state, and again while it stays red, up to N more times. Each suite's attempt is a run of its own
(a suite refused at its start is red for that attempt, and the other red suites still run again), with its own
run folders, `report.txt` and `junit.xml`; the report of attempt k says `Attempt: <suite> - k of N+1; attempt j
was red: <that attempt's report.txt>` (`attempt j was refused at its start, the last report before it: <report.txt>` when
attempt j wrote none), and its `junit.xml` gives each case that failed in attempt j and passed
now a `<flakyFailure message="attempt j: <reason>">` child (the Maven Surefire mark CI readers show as a flaky
test). j is k-1, or the failed attempt before it when the environment cut those between. A suite counts by its last attempt,
but an attempt the environment cut judges nothing and does not hide a failed one before it: the earlier one counts then. After a screen that did not come back, and after a wrong build, no suite is run again. The exit is 0
when every suite's attempt that counts passed and no attempt had a run error (a `(shutdown)`, `(registry)` or `(app folders)` error belongs to no suite and fails the run whichever
attempt had it). With `--shard`, each part runs again its own red suites. A `--retry` out of range, without a
number, or after `case` is a usage error (exit 2).

A run of more than one suite, or with `--retry`, ends with one line per suite:

```
run summary:
  suite     result               cases  report
  smoke     PASSED               1/1    <run folder>\report.txt
  orders    PASSED on retry 2    13/13  <run folder>\report.txt
  invoices  FAILED (2 attempts)  9/10   <run folder>\report.txt
```

`cases` counts the passed cases of the suite's attempt that counts, and `report` is that attempt's `report.txt`. The result
`NOT FINISHED` stands for a suite in which no case failed, but which the environment cut or, after a screen that did not
come back, never let start.

`report.txt` opens with the account of the run, right after its result:

```
Who ran it:
  account: CORP\anna
  machine: PC-17
What ran:
  Deskcheck: 0.1.5
  build: C:\app\App.exe (built 2026-12-22 10:00:00Z, identity: App 1.2)
  suite smoke: first, second
  options: run suite smoke --retry 1
Where it ran:
  machine: PC-17
  session: console
  resolution: 1920 x 1080
  database: main (sqlite), reserved app_main, version 5.12
```

Under the application's line the report lists its **loaded modules**, and `run` prints the same lines before the
first case's first action:

```
Build marker: none was named at launch, so none was checked
Loaded modules: 2, and 57 of the operating system
  App.exe: foreign, version 1.2.0.1024, built 2026-12-22T10:00:00Z, from C:\app, sha256 <64 hex digits>
  Reports.dll: foreign, version 1.2.0.1024, built 2026-12-22T10:00:00Z, from C:\app, sha256 <64 hex digits>, first seen in case second
```

A module is the start file or a library Windows has loaded into the application's process; for a .NET Framework application
also each managed library it has loaded from a file, except the assemblies of .NET Framework itself. The origin after its name is
`build`, `runtime`, `foreign` or, for a file under the Windows folder, `system`; those are only counted. A project names
its build and runtime folders in the `[build]` table (`configuration.md`); without it everything outside the Windows folder is `foreign`. `built` is the file's last write time and `sha256`
the fingerprint of its content. The list is read when the application is up, after each step and at the end of each case,
and a module that came later names the case it was first seen in. The list has limits:

- a module loaded and unloaded within one step can be missed;
- the child processes of the application are not listed, so a build check does not cover them;
- code that a runtime loads by itself (a jar, a Python file, an assembly packed into a single file) is not listed; with a
  `[build]` table the report says that it was not checked;
- a managed library of a .NET Framework application for which the machine has a precompiled image (`ngen`) is not listed: the
  image is (`Own.ni.dll`, below the Windows folder), so a wrong one does not stop a run;
- an application that loads its libraries as shadow copies shows the copies, in the folder it keeps them in; with a
  `[build]` table such a copy is not the build's file and stops the run, unless `runtime_folders` names that folder;
- an application that runs with higher rights than the runner, or on an Android device, says `not read (<reason>)`.

`options` is the command line as given, with the value of a password, token or secret masked. `session` is `console`,
`remote-desktop` or `service`. A run on the fleet also has `host`, the machine that started it, and `lane`, the virtual
machine it ran on; there `account` and `machine` are the lane's. For an application on an Android emulator `resolution` is
the emulator's. A database has a `version` when the project names a query for it (`version_sql` in `configuration.md`); the console says it
before the first case. A fact that could not be read says `not read (<reason>)`.

`run.json` beside `junit.xml` is the same run for a pipeline, so it need not read `report.txt`. The run writes it when it
ends, whatever its verdict; a run that was cut leaves none. With `--retry` each attempt is a run of its own: its `run.json` holds
that attempt's outcome and exit code, and the command's exit code is the one over every suite's attempt that counts. Its first field, `schema`, names the version of the layout,
`deskcheck.run/1`; a later version may add fields, and a reader ignores the ones it does not know.

| Field | Content |
| --- | --- |
| `outcome`, `exit_code` | `passed`, `failed`, `environment` or `wrong-build`, and the exit code |
| `who` | `account`, `machine` |
| `what` | `deskcheck_version`; `suites`, each with its `name` (null for a case run on its own) and `cases`; `options`, the command line, with an option that holds a password, token or secret as `"redacted"` as a whole |
| `where` | `machine`, `host`, `lane`, `session_kind`, `resolution`; `databases`, each with `name`, `engine`, `version`, `reserved` |
| `build` | `folder`; `marker`, each marker named at launch with `kind`, `expected`, `found` and `matches` (null when none was named; in a run that ended before the build check `found` and `matches` are null); `modules`, each with `file`, `folder`, `version`, `built_at`, `sha256`, `origin` and `first_case` (null for one that was there at the start); `os_module_count`; `problems`, the build rule a wrong build broke and each module out of step with the start file |
| `cases` | each with `name`, `suite`, `verdict` (`passed`, `failed`, `not-finished`, `not-run`), `seconds`, `first_failed_check`, `reason` and `attempts` (`number`, `outcome`, in `kind` what interrupted it, in `log_entries` what the application added to its logs meanwhile, each with `log`, `file`, `text` and `source_certain`, and in `log_left_out` what of it is not shown, per `log` the `entries` and `bytes` above the limits and the entries of an `other_process`) |
| `interruptions` | each loss of the screen with its `kind` (`session-disconnected`, `desktop-locked`, `resolution-changed`, `window-minimised`), `started_at`, `ended_at` (null when it lasted to the end) and `case` (null between two cases) |
| `log_entries_between_cases`, `log_left_out_between_cases` | the same for the application's log entries that belong to no case (`[logs.<name>]` in `configuration.md`) |
| `errors` | `name` and `message` of each error of the run that belongs to no case |
| `not_read` | `fact` and `reason` of each fact that was not read; the fact itself is null in its place |

Null without a line in `not_read` are `host` and `lane` of a local run, the `name` of the project's one `[database]`, the
`seconds` of a case that has no time, the `first_failed_check` of a case that did not fail, the `reason` of a passed case and the `kind` of an attempt nothing interrupted. `modules` can have a line there beside its list:
the list was not read at one moment, which the reason names; so can the log entries, when one log of several was not read. A
`run.json` that cannot be written is named in a warning and changes no verdict.

### What the files of a run say about people

A run writes its files into its own folder and sends them nowhere. A pipeline that keeps them keeps this too:

- `report.txt` and `run.json` name the account that ran the run, the machine and, on the fleet, the host and the lane. The
  folders of the loaded modules can hold a user's name (`C:\Users\<name>\...`), and so can the command line.
- With a `[logs.<name>]` table (`configuration.md`) both hold what the application wrote to
  its logs: the names and the records it logs.
- `reads.json` holds every value a case read from the screen, a file or the database, and the pictures show the screen as it
  was. With real customer data in the test database, that data is in them.
- The value of a password, a token or a secret is masked where the run knows it as one: in the command line, and in a log
  entry written as `Password=...`. A secret that the run's sign-in steps type is masked without such a name too, wherever the
  run quotes the application, a database, a fault or the case: in `report.txt`, `junit.xml`, `run.json` and
  `resolved.txt`, in the entries of the application's logs, on the console, error output included, and in the message a
  run ends with, also as bytes shown as `0x...`. `reads.json` masks the ones a sign-in of the run typed. This holds for
  every case of the run, also one before that sign-in. A short password, or one that is a common word, is masked there
  wherever it stands, so choose another for the test user when a report becomes hard to read. Where the files name a suite,
  a case, a control or a path by itself, that name stays whole; in a quoted line, a message or a list of processes or files,
  and in the message a run ends with, such a word is masked too. The password is looked for as it was typed and as the run
  writes it. One that the application shows changed (other letter case, the signs of JSON or XML), or one with a space
  or a Chinese or Japanese character in it that a shortened quote cuts in two, is not recognised. The facts about the machine and the database, pictures and
  the saved Android logcat are not masked.

Decide what your pipeline keeps and for how long. `junit.xml` is enough to show the verdicts; it holds the case names, the
reasons of failed cases with the values they found, and no account.

`report.txt` says where a run spent its time: `Phase timings` per phase, `Suite start-up timings` one line per
establishment of a suite's starting state (restore, fixture, start, sign-in as they happened, so one slow sign-in
among fifty is visible), `Action timings by verb` (per verb the count, total, mean and 95th percentile; an action runs
from its start to the start of the next action of its case, so its waits are billed to it, and `assertions` is one
entry per group of assertions evaluated) and `Case wall-clock timings` per case.

`init` writes no sign-in and no database. A project without `[session] signin` / `signin_as` (and
without a plugin's application sign-in (`configuration.md`, A plugin's application sign-in)) signs
nobody in, so it needs no `[session] default_user`, and a suite that names a `# user:` is refused.
