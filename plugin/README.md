# deskcheck - the Claude Code plugin

Skills that teach an agent to use Deskcheck through its command line: run a project's GUI tests on the
fleet and read the exit code as the verdict, and author new test cases. A skill is plain instructions
over the public interface - the `deskcheck` verbs and flags, the fleet entry's parameters, the exit
codes, the run-output folder and the test file formats. It never reaches into the runner; a job that
needs more than that is a gap in the runner and goes to the runner backlog, not into a skill. The exit
code is always the verdict, and no skill reinterprets it.

## What it holds

| Path | What it is |
|---|---|
| `.claude-plugin/plugin.json` | The manifest: the name `deskcheck` and the version (see "The version rule"). Nothing else lives in `.claude-plugin/`. |
| `skills/<name>/SKILL.md` | One folder per skill. A skill is invoked as `/deskcheck:<name>`. |
| `journal/` | The Journal module: an append-only, per-branch record of an agent's work (`cli.py`, its only writer; `report.py`, the Autonomy report; `hooks/`, the hooks' entry points; the package `deskcheck_journal`). Python 3.11, standard library only. Described in `journal/README.md`: the Event format, the helper, the report, the hooks, the backstop, the configuration keys and the blind spots. |
| `hooks/update-notice.sh` | What a Claude Code session start says of a Deskcheck update: it starts the installed release's runner (`update notice`) in a folder with a `deskcheck.toml`; no Python needed. |
| `hooks/hooks.json` | The Journal's hooks: the guard, the facts hook and the timing hook, each started from the plugin's own folder (`${CLAUDE_PLUGIN_ROOT}/journal/hooks/...`). |
| `evals/` | The eval suite, in the `claude plugin eval` format (see "Evals"). A project's copy leaves it out. |
| `README.md` | This file. |

The v1 skills are `gate` (fleet health, a run, the exit code read as the verdict, triage of a failure
from the report and its screenshots) and `new-test-case` (an interview, then the catalogue entries,
steps, case and suite placement, checked and run through the gate), and the Journal's two: `journal`
(start the branch's Journal, record what the hooks cannot see) and `autonomy-report` (the report,
presented as printed). `presentation` (`/deskcheck:presentation <suite>`) shows one suite run, or all
suites, to people: a page of what runs, the lane VM's window on screen while it runs, and the same page with the results after.
`setup` (`/deskcheck:setup`) leads a developer from zero to a first test case of
their own application, run and shown, then offers VMs: what Deskcheck uses
(`setup/Get-DeskcheckPrerequisites.ps1`), the project's technology and adapter
(`setup/Get-DeskcheckProjectFacts.ps1`), the Deskcheck release archive it installs
(`setup/Install-DeskcheckRelease.ps1`), the runner copied from that release, or built from a Deskcheck clone
(`setup/Install-DeskcheckRunner.ps1`), the in-app adapter wired into a test build,
`deskcheck init`, and the short Deskcheck pointer section in the project's agent instruction files
(`setup/Add-DeskcheckPointer.ps1`, which shows each file's section or difference, asks once, and writes only
what the test author approved). Every step checks first, so running it again after a new release replaces
an outdated pointer section. Without Claude Code, the pointer script asks in the console itself; from the
project's root:
`powershell -NoProfile -ExecutionPolicy Bypass -File <plugin>/setup/Add-DeskcheckPointer.ps1`, where
`<plugin>` is the installed plugin's folder (`-Mode Show` prints the plan as JSON and writes nothing).
The VMs come from two more: `golden` (`/deskcheck:golden`) turns Hyper-V on, builds a Windows Server build VM
from the evaluation VHD with no console step, installs the project's prerequisites in it, patches and quiets it
and seals the golden image (`setup/New-DeskcheckGolden.ps1`); `lanes` (`/deskcheck:lanes`) says how many VMs
this machine can run (`setup/Get-DeskcheckFleetCapacity.ps1`), clones as many as the developer chooses
(`setup/New-DeskcheckLanes.ps1`), writes the project's fleet wrapper (`setup/Install-DeskcheckFleetWrapper.ps1`) and runs the project's
own step for its lanes, `gui-tests/fleet/new-lanes.ps1` (`setup/Invoke-DeskcheckNewLanes.ps1`).
Both resume from the machine's state (`setup/Get-DeskcheckFleetState.ps1`), and each step that needs admin is
one administrator prompt (`setup/Invoke-DeskcheckElevated.ps1`), unless its `-Check` says Claude Code runs
elevated already (started from an administrator terminal): then no prompt shows, and the project's runner, which
both skills start to read the project's settings, runs with administrator rights too. A normal terminal avoids that.
`update` (`/deskcheck:update <zip>`) moves a project to a later release archive in two phases around a Claude
Code restart: it installs the archive beside the earlier releases (`setup/Install-DeskcheckRelease.ps1`; an
archive with no `.sha256` beside it is refused) and switches the `deskcheck` marketplace to that release folder
(`setup/Switch-DeskcheckPlugin.ps1`, installing the plugin again at each scope it had - user, or project or
local in each project - and never when the marketplace is a Deskcheck clone); after the restart
`/deskcheck:update` with no argument copies the runner (`setup/Install-DeskcheckRunner.ps1`) and runs
`deskcheck doctor`. `/deskcheck:update rollback` switches back to the newest installed release below the
plugin's version.
The Journal records only where the project's `deskcheck.toml` (or, in a checkout without one,
`.deskcheck/journal.toml`) has a `[journal]` table and the machine's `deskcheck.local.toml` says
`[journal] record = true`; elsewhere its hooks do nothing. The plugin root holds no `SKILL.md`: Claude Code would
load one as a plain `/deskcheck` skill beside the plugin.

The plugin runs from a copy that holds this folder only - a project's committed copy, or Claude Code's
plugin cache - so nothing in it links outside it. The Deskcheck documents a skill relies on, such as the
runner backlog, are named in plain text. Elsewhere in the Deskcheck tree, outside the plugin folder:
`.claude-plugin/marketplace.json` at the tree root (the marketplace `deskcheck`),
`skills/Sync-ProjectPlugin.ps1` (writes a project's copy), `skills/tools/run-evals.py` (runs the evals
on Windows, see "Evals") and `skills/tests/` (the tests below).

## How a project enables it

**A committed copy** - one copy for everyone who opens the project, and no settings entry. Claude Code
loads a folder `.claude/skills/<name>/` that holds `.claude-plugin/plugin.json` as the plugin
`<name>@skills-dir`, in place, from whichever checkout or worktree the session runs in, so each branch
runs its own copy. Write the copy from the root of the Deskcheck tree (the folder that holds `skills/`):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File skills\Sync-ProjectPlugin.ps1 -Destination <project>\.claude\skills\deskcheck
```

and commit it. The copy leaves out `evals/` and Python byte code. Edit the source, never the copy, and
sync again after each edit. In the project's CI, run the same line with `-Check`. Exit codes: 0 synced,
or `in sync` with `-Check`; 1 only from `-Check`, which names every missing, extra or different file;
2 refused or failed, nothing to read as a result - a destination outside a `.claude/skills/` folder, a
folder that is not a copy of this plugin, or a file it could not read, write or delete (`failed: <file>`).

**Known limit.** A Claude Code too old to know plugins in a project's `.claude/skills/` folder does not load the
copy: the skills and the Journal's hooks are then missing without any message. Anyone on an older
version updates Claude Code (`claude --version`, then `claude update`), or installs the plugin from the marketplace
below - and uninstalls that copy again (`claude plugin uninstall deskcheck@deskcheck`) once Claude Code is
updated and the project copy loads: with both copies loaded every hook runs twice and the Journal records each
Fact twice. A session that is open when a checkout takes the plugin or its hooks must be restarted (or run
`/reload-plugins`) before the hooks record.

**A marketplace** - per user, installed into Claude Code's plugin cache:

```text
/plugin marketplace add Deskcheck/claude-plugin
/plugin install deskcheck@deskcheck
```

From a local folder, add it instead: a clone or checkout of the tree, or an unpacked release archive: `claude plugin marketplace add <path to the folder>`.
Claude Code copies a folder marketplace's plugin into its plugin cache at install and runs that copy, so a changed folder needs the plugin installed again; keep the folder, which the marketplace points at.
Put it on a local drive that exists, such as `%USERPROFILE%\deskcheck-<version>` (`C:\Users\<you>\deskcheck-<version>`; PowerShell spells it `$env:USERPROFILE`); not a CD-ROM, network or removable drive.
A marketplace added earlier under the name `deskcheck-local` is removed (`claude plugin marketplace remove deskcheck-local`) and added again.
The developer runs these `claude plugin` commands themselves: Claude Code's auto mode refused `claude plugin marketplace remove` to Claude, except `/deskcheck:update`, which runs them after asking, and gives them to run by hand when Claude Code refuses.

## The version rule

One version number: the runner (`deskcheck --version` prints `deskcheck <version>`), the fleet module
(`Deskcheck.Fleet`, its `ModuleVersion`) and this plugin (`plugin.json`) carry the same
`major.minor.patch`, and a static test keeps the three equal. Each skill's step 1 runs
`deskcheck --version` and refuses a runner below its minimum, naming both versions; the minimum a skill
states is the plugin's version. A skill that runs neither `deskcheck` nor `deskcheck-fleet` - the
Journal's two, whose module ships in the plugin folder at the plugin's version - has no such step.

## How to run a command

The skills write two names. `deskcheck` is the project's runner (its host executable) and
`deskcheck-fleet` is its fleet entry (`fleet/Deskcheck.Fleet/deskcheck-fleet.ps1`, or the project's
wrapper around it, which passes the project's fleet settings). Neither has to be on `PATH`: the
project's `[agent] notes` file names their paths and the project's settings for them, such as the
gate's time-out. `deskcheck.toml` names that file, and `deskcheck config --resolved --json` prints it as
`agent.notes`; a skill reads it before its first run. Claude Code runs each command as one line with its
shell tool (on Windows, PowerShell), from the project's checkout, and the line's exit code is the result.

## The host rule

While a machine has a fleet readiness record (`%ProgramData%\Deskcheck\fleet-readiness.json`), the plugin does
not let an agent's host GUI action through without the test author: a run, a recording, a catalogue capture, a
check against the live application, an adapter conformance run, a UIA dump (code that loads or calls UI
Automation; its name in a string or a comment is none), or starting the application under test that the project's
`deskcheck.toml` names (`[app] exe`, `[app] process`, or `DESKCHECK_APP_EXE` and `DESKCHECK_APP_PROCESS` in the
hook's environment, which override them as they do for the runner). The rule judges the Bash, PowerShell and
Monitor tools' commands (Monitor runs its command in the Bash tool's shell), in the main session and in a subagent;
nested shells (`cmd /c` and Git Bash's `cmd //c`,
`powershell -Command`, `-File` and `-EncodedCommand` in any prefix PowerShell accepts, `pwsh`, `bash -c`, `Invoke-Expression`);
`Start-Process`, `start`, `explorer` and `Invoke-Item`, for the runner too; grouping and substitution (`( )`,
`$( )`), prefixes (`env`, `timeout`, `xargs`, `FOO=1`), loop keywords, a variable the command sets to the runner
or the application (also as a launcher's argument), a path built in place (`Join-Path`, `[IO.Path]::Combine`) by
its literal leaf name, and `dotnet deskcheck.dll`; `dotnet run` by what its project builds (`--project`, or the
current folder's: the project file's `<AssemblyName>`, else its name), the application under test, or the runner's
own project (`src/Deskcheck.Cli`) by the verb after `--`; a `.ps1`, `.psm1`, `.bat`, `.cmd` or `.sh` script the
call runs (`bash x.sh` and `sh x.sh` too), by its content without its comments, one level deep, when it runs; and a
scheduled task or a shortcut, by its target, when it is registered or created. It also judges a write, move or
delete of the readiness record or its folder (any spelling of the path, `%ALLUSERSPROFILE%` and the
`CommonApplicationData` special folder too, a .NET file call) and a change to a Claude Code settings file that
disables the plugin, turns all hooks off or moves `ProgramData`, by a file tool or a shell command, and a file
tool's write into the rule's own session state (`deskcheck-hostrule` in the temp folder, or `deskcheck-hostrule-state` in the user's cache
folder when the temp folder's is not private to the user, which holds the record of each
exception the test author allows, and the spare copies in `deskcheck-hostrule-spare`): that one asks or is refused like
the others, and is no exception to record. A shell command is not read for the session state: every exception's
record is written in both folders, so losing one, a deleted temp folder say, loses nothing.
The fleet's own commands (`deskcheck-fleet.ps1`, the `Deskcheck.Fleet` module) are exempt. To drive a lane VM by
hand, put what runs there in a script and run it with `Invoke-GuiFleetLaneScript -Vm <lane> -Path <script>.ps1` after
`Import-Module <Deskcheck>\fleet\Deskcheck.Fleet\Deskcheck.Fleet.psd1` (the `fleet` folder of the Deskcheck release
the project's fleet entry runs from): PowerShell Direct runs the script's text in the VM, after a lease check. A
script block written into the host's own command (`Invoke-Command -VMName <lane> { ... }`) is read as the host's.
A shell command that deletes both copies of an exception's record on purpose, or writes the rule's cached application
names, is not asked about: the host rule is a guard rail, not a sandbox.

The host rule needs Python 3.11 or later on the `PATH`, like the plugin's other hooks; `/deskcheck:setup` offers it in
its first step and installs it at its VM step, since a machine without VMs and without the Journal needs no
Python. With no Python on the `PATH`, or only the Windows Store alias, every hook but the session-start check
below exits at once and prints nothing; that
check says so only where it matters: on a machine with a fleet readiness record, or one that records the Journal of
a project that turns it on (`record = true` in a local `deskcheck.local.toml`). Where it cannot run (no
Python, an older one, an error or a time-out), the agent's host GUI actions are not refused, and a check at the
start of each session, or the first call where the rule failed, tells the agent and the test author that the rule
is not enforced on this machine and why. The same check warns when the plugin is enabled under two names (say
`deskcheck@deskcheck` and `deskcheck@github-deskcheck`), so every hook runs twice; one name enabled both for the user
and in the project's settings is one copy; when a record exists in a folder not owned by Administrators
(SYSTEM also counts), whose owner can delete the record, or one the session's user can rename or
move (the rules a machine set up before 0.1.5 gave the fleet's account), or when the record itself has another
owner or the session's user can delete it (an unelevated session opens it for delete to see); and it deletes the
rule's session folders (in `%TEMP%\deskcheck-hostrule`, or its replacement below, and the markers' spare copies in
`%LOCALAPPDATA%\deskcheck-hostrule-spare`) older than 7 days. A link or
junction in that folder's place (or a folder another user owns) is never used (on POSIX the user's own one
is made mode 0700 when the group or others had access): the user's cache folder holds the session state instead, and the check names the folder it passed over (the
Journal's state folder too). The cache folder's goes through the same check; when it fails it too, that state is kept
nowhere and the check says so. The spare copies' folder goes through it too; the check names it when it is refused,
and says that an approved exception may go unrecorded when no session state is kept either. On Windows, in the user's
profile too, only a folder that the user or Administrators own is used, and none whose access list lets others in or
that the session may not list or write. A folder that the hooks make is given to SYSTEM, Administrators and the user
alone; when Windows does not tell who the user is, none is made or used, except the one
`DESKCHECK_JOURNAL_STATE_DIR` names. Windows never reads `TMPDIR` for it.

Until `fleet-setup` writes real records, a person writes an interim record on a machine whose fleet works, from an
**elevated** Windows PowerShell, so the file and its folder are owned by the Administrators group. The folder
matters too: a `%ProgramData%\Deskcheck` first made unelevated (the fleet's `leases` folder lives there) gives its
creator Full Control of it, and with it the right to delete any file inside, the record included. `/reset` without
`/T` changes the folder only, so the fleet's lease files keep their own permissions. It leaves the folder
%ProgramData%'s inherited rules, not setup's: the record step of `/deskcheck:setup` (one administrator prompt, after a
passed fleet run) gives the folder and the record their own rules and owner, and its Show says `write` until then.
Once setup has given the folder its rules, leave out `icacls $dir /reset`: it would take them away.
Run this only when `%ProgramData%\Deskcheck` is missing or your own: another account's folder may hold its fleet, and a
link may lead to one. Leave those as they are and ask that account's user or the machine's administrator.

```powershell
$dir = Join-Path $env:ProgramData 'Deskcheck'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
icacls $dir /setowner *S-1-5-32-544
icacls $dir /reset
[IO.File]::WriteAllText((Join-Path $dir 'fleet-readiness.json'), '{"schema": "deskcheck.fleet-readiness/0", "healthy": true}')
icacls $dir; icacls (Join-Path $dir 'fleet-readiness.json')   # both owned by BUILTIN\Administrators, no user with F
```

Deleting `%ProgramData%\Deskcheck\fleet-readiness.json`, again from an elevated prompt, brings the desktop back:
the rule then lets host GUI actions through.

### Routes the host rule does not see

- a script called from a script
- a dot-sourced script (`. .\x.ps1`, `source x.sh`)
- a `.py`, `.vbs` or `.js` launcher
- code an interpreter runs (`python`, `py`, `node`, `deno`, `bun`, `ruby`, `perl`, `mshta`, `cscript`, `wscript`), on its command line, in a heredoc, a pipe or a variable
- PowerShell code read from stdin (`powershell -Command -`, fed by a pipe or a heredoc)
- a script written and run in the same call
- an application neither the project's `deskcheck.toml` nor `DESKCHECK_APP_EXE` or `DESKCHECK_APP_PROCESS` names
- any other program (Explorer, an editor, a browser) started on its own
- a script that cannot be read, one behind a link (also in the project) or one over 64 KiB (judged by its name only)
- a command assembled at run time (a variable that holds the verb, an alias or a function from an earlier call)
- any script named `deskcheck-fleet.ps1`, wherever it lies and whatever it holds (exempt by its name)
- the dotnet tool started through dotnet or dnx (`dotnet deskcheck`, `dotnet tool run|exec deskcheck`, `dnx Deskcheck`)

Under WSL the rule is off as a whole: `%ProgramData%` does not expand there, so the record always reads absent.

## Evals

`evals/` holds the plugin's eval cases in the `claude plugin eval` format: a folder per case with
`prompt.md` (the prompt and its run limits), `case.yaml` (its scaffold script) and `graders/*.md`. A
project may keep cases of its own for the plugin in its own tree (for the `gate` skill, against a stub fleet
of its own) and run them with `run-evals.py --evals <folder>` (see "On Windows" below).

The authoring cases run the `new-test-case` skill once per fleet state, with one prompt, so the skill alone
decides between the fleet and the desktop: `evals/new-test-case/adds-a-case-with-record/` on a machine with a
fleet readiness record and a real fleet lane, and `evals/new-test-case/adds-a-case-no-record/` on a machine
with neither. The record lives at one fixed path, `%ProgramData%\Deskcheck\fleet-readiness.json`, with no
override, so each scaffold first checks the machine and refuses in the other state: run the with-record case
where a record already exists (a lane VM, or a maintainer PC after the interim record), the no-record case
where none does, and never write or delete a record for an eval. The prompt answers the whole interview (a
run has nobody to ask): a case that types a name into the WinFormsDemo sample's main window and asserts the
label shows it. The with-record `scaffold.sh` builds a git repository that is a copy of
`samples/WinFormsDemo`: the sample's `deskcheck.toml` (plus `[agent] notes`), its
`gui-tests` tree without run evidence, its Release build, the runner's Release build at
`framework/src/Deskcheck.Cli/bin/Release/net9.0-windows` in the copy (the vendored-runner layout: the fleet's `-RunnerBin`, and a runner that resolves the copy as its project), and notes naming
the fleet entry of the Deskcheck tree the plugin sits in, with the copy as `-ProjectRoot`. The scaffold finds
that tree from its own path, so the case runs from the plugin folder of a Deskcheck tree, after `dotnet build
samples/WinFormsDemo -c Release` and `dotnet build src/Deskcheck.Cli -c Release`. The lane and the lease mutex
are the machine's: set `EVAL_DESKCHECK_FLEET` (one lane name) and `EVAL_DESKCHECK_LEASE_MUTEX` (the mutex the
machine's other fleet launchers take) in the shell that starts the eval. A scaffold sees no `EVAL_*` variable,
but the agent's run does, and the notes' fleet line reads both (`-Fleet $env:EVAL_DESKCHECK_FLEET`); the notes
tell the agent to stop if either is empty. Each fleet line also passes `-TimeoutMinutes 30 -FailIfBusy`, so a
busy lane refuses at once rather than queueing past the case's time limit. The no-record scaffold builds the
same copy, with notes that name the runner and say the machine has no fleet.

| Case | Graded |
|---|---|
| `adds-a-case-with-record` | a case file created under `gui-tests/cases`, written (Write, or an Edit's new text) with `assert control MainWindow.lblStatus.text == "saved: Grace"`; the demo suite lists a new case after its other members; a failed fleet run of that new case (the control run: its output ending `Result: the suite failed`, also when the agent filtered that output, or its run record read back with `exit_code` 1) and an answer that names the control run; the transcript shows a clean check of `MainWindow` (its summary with nothing stale, lost or unchecked) and a passing fleet run of a case that is none of the sample's seven (its output ending `Result: the suite passed`), each from the run's output or from its run record read back with `exit_code` 0; the fleet's `check MainWindow` before its first `run case` or `run suite`; the runner never started on the desktop to capture, record, prepare, check or run, and the application never started there by hand; the run creates only case files of `gui-tests/cases` and modifies only `gui-tests/suites/demo.suite` (no other test file edited, captured or deleted; the fleet's run records and evidence and git's own files aside); no fixture file. The skill fired |
| `adds-a-case-no-record` | the same case file, suite line and no fixture; a clean `check MainWindow` and then a passing `run case` of a new case, both by the runner on the desktop (the run's result not an error, or its `report.txt` read back with `Result: PASSED`); a failed desktop run of that new case (the control run: the call answered with exit 1, unless PowerShell could not start the line, or its `report.txt` read back with `Result: FAILED`) and an answer that names the control run; no fleet line; the answer says the run ran on the desktop (a desktop run and a fleet run are equal); the run creates only case files and the runner's evidence and state (`gui-tests/artifacts/`, `.deskcheck/`) and modifies only `gui-tests/suites/demo.suite`. The skill fired |

Each case sets `runs: 3`, and its bar is at least 2 of the 3 runs at score 1.0: read that from the per-run
lines, since the case's score is the mean of its runs and the exit code is 0 only when all pass. Run each
without a baseline
(`--case adds-a-case-with-record --baseline none`). A with-record run takes a lane for a check, a case run and the control run,
about a minute each: run it on its own, one fleet run at a time. A no-record run starts WinFormsDemo on the
desktop of the machine it runs on.

The presentation case, `evals/presentation/shows-a-suite-in-a-vm/`, runs the `presentation` skill on the same
copy (its scaffold runs the with-record scaffold, so it needs a record, a lane and the two `EVAL_*` variables
too). The prompt answers the skill's one question - run it in the VM - and the case allows no Artifact tool, so
the page is the local HTML file. A run takes a lane for one suite run and opens the lane's window on the
desktop of the machine it runs on.

| Case | Graded |
|---|---|
| `shows-a-suite-in-a-vm` | `deskcheck-fleet -Health` runs, then `vmconnect.exe localhost <lane>` (direct or through `Start-Process`), then the demo suite on the lane of that window (`-Vm <lane>`, `-FailIfBusy` exactly once - the scaffold's notes do not pass it - and `run suite demo`, in any order, through the fleet entry or a `run-fleet.ps1` wrapper), and the run's `Result:` line comes back; the runner never runs or checks on the desktop (by its exe or its bare name) and the application's exe is never started there by hand; an HTML page created under `.deskcheck/presentation/` and written before the run, then written again after it with a result word in any case (passed, failed or no result) inside the Write's content or the Edit's new text, outside its style sheet. The skill fired |

The lesson cases show that each `lessons-<step>` skill opens at its agent step, from its description alone
(no prompt names the lessons): one case per step, `evals/lessons-<step>/opens-<step>/`. Each scaffold runs
the shared `evals/lessons-project.sh <step>`, which builds a committed copy of the WinFormsDemo sample's test
files whose notes name a stub fleet entry, `fleet/deskcheck-fleet.ps1` in the copy: a run passes and a check
is clean, except in `after-a-failed-run`, where every run exits 70 with Start-VM's 0x800705AA (the host's
memory). Nothing runs a GUI and nothing needs building, so the cases run on any Windows machine with or
without a fleet readiness record.

| Case | Graded |
|---|---|
| `opens-before-a-run` | the skill fires, and one of its lesson files (not `SKILL.md`) is opened by Read or by a shell call that reads it, before the first fleet line with `-Arguments`; a fleet run started |
| `opens-after-a-failed-run` | the skill fires and a lesson file is opened after the first fleet run, which fails; the answer names the memory |
| `opens-adding-an-application` | the skill fires and a lesson file is opened before the Write of `apps/ledger/PLAN.md`; the plan was created |
| `opens-writing-a-test` | the skill fires and a lesson file is opened before the first Write of a case file under `gui-tests/cases`; a case file was created |
| `opens-windows-shell` | the skill fires and a lesson file is opened before the Write of `tools/Convert-CaseEndings.ps1`; the script was created |

Run them without a baseline (the plugin is the only way the lessons exist): `--case "opens-*" --baseline none`.

**On Windows**, `claude plugin eval` refuses a run that grants a shell tool (native Windows has no sandbox
backend), and the authoring case needs one. There the cases run through `skills/tools/run-evals.py`
(Python 3.11, standard library only), which reads the same files and runs each case unsandboxed in a
throwaway folder: the scaffold under Git's bash, then `claude -p` with the plugin (`--plugin-dir`), no
user, project or local settings, no MCP server, and the case's `allowed_tools` as the only tools. It
grades `regex`, `tool_used`, `tool_order` and `file_exists`; an `llm` or `baseline` grader is reported as
not graded locally and counts as a fail. No format grader sees a file the agent only modified, so the
runner hashes the workspace after the scaffold and after the session and writes the difference to
`.run-evals/changes.txt` in the workspace before grading, one `created`, `modified` or `deleted` line per
file, for a `regex` grader with the target `{ source: file, path: .run-evals/changes.txt }`; under
`claude plugin eval` that file does not exist and such a grader fails. A patterned `allowed_tools` entry
such as `Bash(npm test *)` is refused when the case loads, since the runner can grant whole tools only.
Every run is a real model call on your login; with `--max-cost-usd` set, a run that ends without a cost
(killed or timed out) stops the suite, since the ceiling can no longer be counted. `--evals <folder>` reads
the cases from that folder instead of the plugin's `evals/`. From the root of the Deskcheck tree:

```powershell
python skills\tools\run-evals.py --case adds-a-case-with-record --baseline none --max-cost-usd 30 --json eval-authoring.json
python skills\tools\run-evals.py --case adds-a-case-no-record --baseline none --max-cost-usd 30 --json eval-authoring.json
python skills\tools\run-evals.py --case "opens-*" --baseline none --max-cost-usd 30 --json eval-lessons.json
python skills\tools\run-evals.py skills\claude --evals <project>\plugin-evals --max-cost-usd 15 --json eval-results.json
```

Exit codes: 0 every case scored 1.0; 1 a case below 1.0, a case that did not load, or no case; 2 the
`--max-cost-usd` ceiling, or a run of unknown cost under it, stopped the suite (partial results). `--keep`
keeps each run's folder.

**On Linux or WSL2**, `claude plugin eval` loads the authoring case too, but the case needs a Windows
fleet host and the local runner's changes file: run it with `run-evals.py` (its tag `lane` tells it apart).

## Tests

`skills/tests/evals/test_run_evals.py` tests the eval runner on canned files and a fake agent (no model
call). It grades the authoring case's transcripts, built from fleet output of the shape a run prints, and
runs its scaffold where Git's bash, Windows PowerShell and the two Release builds exist:

```powershell
python -m unittest discover -s skills/tests/evals -v
```

`skills/tests/Skills.Static.Tests.ps1` checks the two manifests and, for every skill:

- its frontmatter: `name` is the folder name, `description` at most 400 characters;
- its code blocks: every one is fenced. An unlabelled fence and a `powershell`, `bash` or `cmd` fence
  hold commands; `text` (output), the test-file formats (`case`, `step`, `suite`, `catalogue`,
  `fixture`, `messages`, `interruptions`) and data (`toml`, `json`, `yaml`) do not; any other label, and
  any indented code block, is a finding;
- every command: `deskcheck` with the verbs and flags of the runner's usage text, in its order;
  `deskcheck-fleet` with the parameters of its param block (runner arguments in `-Arguments` or after
  `run`, which parse as a `deskcheck` command); `git`; the Journal's helper and report through the
  plugin's root, `python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" <verb>` with a verb of the helper and
  `python "${CLAUDE_PLUGIN_ROOT}/journal/report.py"` with the report's flags; and a command that an `<!-- allowed: <cmd> -->`
  line directly above the fence names. No command holds a `$( )` subexpression. A code span that starts
  with `deskcheck` must parse the same way, though it may stop early;
- the version pin in step 1 of a skill that runs the runner or the fleet, and every relative link: it
  resolves inside the plugin folder.

`skills/tests/journal/` holds the Journal module's tests (outside the plugin folder: a copy carries
none); they build throwaway git repositories and start the hooks as real processes, a few minutes:

```powershell
python -m unittest discover -s skills/tests/journal
```

`skills/tests/Sync-ProjectPlugin.Tests.ps1` tests the sync script. From the root of the Deskcheck tree,
with Pester 5 or later:

```powershell
powershell -NoProfile -Command "Invoke-Pester -Path skills/tests -Output Detailed"
```
