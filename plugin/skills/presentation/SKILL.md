---
name: presentation
description: Use to show a suite run to people - a meeting or a screen recording - with a page of what runs, the lane VM's window on screen while it runs, and the same page with the results after; one suite or all suites. Triggers on "presentation", "present the suite", "show a suite run", "show all suites", "demo the tests", /deskcheck:presentation <suite>.
---

# Presentation

One suite, or all suites, run so that people can watch it. The presenter invokes this skill; the viewers watch
the screen or the recording. A run in a lane VM and a run on the developer's desktop are equal: each
is a real result, and the page says where it ran. The skill runs and shows: it never edits a test or
the application, never re-runs anything to get a green, never calls a failure flaky, and never writes, moves
or deletes the fleet readiness record. Run commands as [gate](../gate/SKILL.md)'s "Running a command" says.

**Pace.** Each run line below ends with `--pace <seconds>`, a wait before each action and check so viewers can
follow: `<seconds>` is `1` unless the presenter names another (0.1 to 10); for no pace, leave it out.

## Steps

1. **Version.** Run `deskcheck --version`. Refuse below 0.1.4, naming both versions (for example: the runner
   is 0.0.9, this skill needs 0.1.4 or later), and stop. A `deskcheck` that is not on PATH is at the path the
   project's notes give (`[agent] notes` in `deskcheck.toml` names that file); with no notes but a fleet
   wrapper `run-fleet.ps1` beside `deskcheck.toml`, it is the Release `deskcheck.exe` the fleet pushes,
   under the wrapper's `-RunnerBin` default taken from the repository root (that folder holds Debug builds
   too); with neither, say so and stop.
2. **The project's notes.** Run `deskcheck config --resolved --json` and read `agent.notes` in full: the
   paths of `deskcheck` and `deskcheck-fleet`, the settings the project passes and its rules. Notes that name
   no fleet entry, or no notes at all, with a fleet wrapper `run-fleet.ps1` beside `deskcheck.toml`: step 6
   runs through the wrapper. Health then runs on the fleet entry the wrapper names
   (`fleet\Deskcheck.Fleet\deskcheck-fleet.ps1`), with `-ProjectRoot` the project and `-RunnerBin` the
   wrapper's default. No notes and no wrapper: say so and use the plain names.
3. **Fleet and suite.** The machine has a fleet when
   `Test-Path "$env:ProgramData\Deskcheck\fleet-readiness.json"` answers `True` or the notes name one.
   With a fleet, run `deskcheck-fleet -Health` with the settings the notes give:

   ```
   deskcheck-fleet -Health
   ```

   Its last line is the verdict. A Health exit of 70 or 71 prints no verdict: no VM is offered, and say why.
   A free lane is a lane line with `lease=free`, `checkpoint=True` and `gsi=True`, and no `[ERROR]` line
   naming it; a busy lane is another session, not a fault. Then read the suite's file (ask for a missing
   name), `<tests>/suites/<name>.suite` with `<tests>` the resolved `tests` folder, and each case it lists.
   All suites: every `.suite` file, in `<tests>/enrolment` order, then the rest by name; one page, one
   window, one run per suite. With a wrapper, look at what it checks before a run, before the page goes up
   (most need the application's exe in its `app\`). Not built: say so, name the build the project's README
   gives, and build only on the presenter's word; the run after that build is the first run, not a retry.
   Named cases another skill hands over (setup's sample): its `deskcheck`, `deskcheck-fleet` and project win
   over steps 1-2 (no notes); read each case; one page, one window, one `run case <name>` per case, in order.
4. **Ask once: a VM or the desktop.** Offer the VM only with `Fleet OK` or `Fleet DEGRADED` and a free lane.
   With no fleet, `Fleet NOT OK` (report its `[ERROR]` lines), or a Health exit of 70 or 71, say why and offer
   only the desktop, or stopping - never a silent fallback. Named cases run where that skill says, unasked; a
   lane that cannot run them is reported (step 6), never on the desktop.
5. **The page, before the run.** Headline: the application and the suite name ("sample runs" for named cases).
   Then where it runs (the lane, or "your desktop"), and each case in suite order with one sentence on what it
   checks: the case's comment block after its header (lines of `#` or `##`); its format v1 declarations
   (`# case:`, `# fresh-preparation:`, `# check:`, `# database-args:`, `# start-window:`) say where that block
   starts and are not the sentence. A case with no such block gets a sentence Claude writes from its steps,
   marked "written by Claude". All suites: one block per suite, in run order, its cases under it. End with
   "the run is in progress". Plain words for a viewer new to Deskcheck; no exit codes in the headline. Publish
   it as an Artifact when the session has the Artifact tool; otherwise write the same page to
   `.deskcheck/presentation/<run-stamp>.html` in the worktree (named cases: in the handing skill's project),
   with a meta refresh every 10 seconds while the run is in progress, and open it in the default browser
   (`Start-Process <the page's path>`). In a git repository first run `git check-ignore <the page's path>`;
   when it prints nothing the page is not ignored: say so, since it names the lane and must not be committed.
   Give the developer the link or the path first.
6. **In a VM.** Take one free lane and open its window as [vm-window.md](vm-window.md) says: a basic session,
   the setting read in one call, the presenter's steps given, the window opened in the next call, its Id kept,
   and the run started only on the presenter's "go", or at once when the presenter said to start without
   waiting. Run `deskcheck-fleet -Vm <lane> -Arguments 'run suite <name> --pace <seconds>'` with the notes'
   settings, in the background, adding `-FailIfBusy` unless the settings already pass it; a `-Vm` in the
   settings is replaced by the window's lane, never given twice. Never leave out `-Vm <lane>`: without it the
   fleet picks any lane, not the one in the window. All suites: the next run starts when the last one ends.
   Exit 71 because another session took the lane: close the first window, open the window of one other free
   lane once, update the page's "where it runs", and run there. A second 71, or no other free lane: stop and
   go to step 8, where the page shows refused and the window is closed - never on the desktop.
7. **On the desktop.** Say first that the run is on the developer's desktop, which it will drive. Then run
   `deskcheck run suite <name> --pace <seconds>` in the background. Tell the presenter to keep hands off the
   mouse and keyboard and not switch windows until the run ends, with the desktop unlocked. With a fleet
   readiness record the host rule asks the developer to allow that one call; a refusal is reported, never
   worked around.
8. **The page, after the run.** Update the same page (the same link or file): each case passed or failed, the
   total time, for a failed case its failed step and its screenshot, and in small print the branch, commit
   and lane of the provenance header. Find `report.txt` and the screenshot as gate step 7 says; an Artifact
   takes the screenshot through the page's assets, a local page by its path relative to the page. All
   suites: one block per suite and the total time. No retry during a presentation; the page shows each exit
   code by the [results table](results.md), never a refusal or no result as failed. A local page: drop its
   meta refresh and open it again with `Start-Process`. Close the lane's window by its Id
   (`Stop-Process -Id <Id>`, [vm-window.md](vm-window.md)). **Limits:** a failed case is shown as failed;
   never edit a test or the application to change what the page shows, never re-run for a green, never call
   one flaky.
