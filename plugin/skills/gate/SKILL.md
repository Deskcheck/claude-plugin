---
name: gate
description: Use to run a project's GUI tests on the Deskcheck fleet and read the exit code as the verdict - the gate (every enrolled suite), the regression list, one suite or one case, or fleet health - and to triage a failed run from its report and screenshots. Triggers on "run the GUI gate", "run enrolled", "run regression", "is it green in the GUI", "fleet health", "run suite <name>", "run case <name>".
---

# Gate

The fleet drives the real application from outside, in a lane VM, and the exit code of the run is the verdict.
While the machine has a fleet readiness record (`Test-Path "$env:ProgramData\Deskcheck\fleet-readiness.json"`
answers `True`), never run on the developer's desktop: the desktop is the test author's exception to give,
never yours, and the record is never yours to write, move or delete. With no record and no fleet in the
project's notes, skip step 3, say first that the run drives this desktop (hands off, unlocked), run the same
arguments with `deskcheck` itself, and read its exit code with step 5's table (the runner's 3 as 70): a
desktop run and a fleet run are equal; report that it ran on the desktop. Report what a run says: never edit a
test or the application, re-run nothing to get a green, never reinterpret an exit code. What the commands
below cannot do is a runner gap: name it as one.

## Steps

1. **Version.** Run `deskcheck --version`; it prints the runner's version. Refuse below 0.1.5, naming both
   versions (for example: the runner is 0.0.9, this skill needs 0.1.5 or later), and stop. A `deskcheck` that
   is not on PATH is at the path the project's notes give (`[agent] notes` in `deskcheck.toml` names that
   file); with no notes but a fleet wrapper `run-fleet.ps1` beside `deskcheck.toml`, it is the Release
   `deskcheck.exe` the fleet pushes, under the wrapper's `-RunnerBin` default taken from the repository root
   (that folder holds Debug builds too); with neither, say so and stop.
2. **The project's notes.** Run `deskcheck config --resolved --json` and read `agent.notes`: the project's
   notes file, relative to the folder that holds `deskcheck.toml`. Read all of it before going on. It names
   the paths of `deskcheck` and `deskcheck-fleet`, the settings the project's gate passes (such as a time-out)
   and the project's rules for when the gate runs - follow them, and stop where they say so. No `agent.notes`,
   or no such file: say so. Notes that name no fleet entry, or no notes at all, with a fleet wrapper
   `run-fleet.ps1` beside `deskcheck.toml`: step 4 runs through the wrapper, and Health runs on the fleet
   entry it names (its `-DeskcheckFleetScript` default), with `-ProjectRoot` the project and `-RunnerBin` the
   wrapper's default. No notes and no wrapper: use the plain names and no extra settings.
3. **Health, every time**, with the settings the notes give: `deskcheck-fleet -Health`. The last line is the
   fleet's verdict. `Fleet OK` and `Fleet DEGRADED` (both exit 0) go on: a run skips a lane it cannot use,
   with a warning. `Fleet NOT OK` (exit 1) is a stop: report its `[ERROR]` lines and change nothing.
   Any other exit code reads as in step 5's table.
4. **Run** from the worktree that changed, with the settings the notes give added to the line:

   ```
   deskcheck-fleet -Arguments 'run enrolled'
   ```

   `run enrolled` is the gate. When asked for less or more, run one suite (`deskcheck-fleet -Arguments 'run
   suite <name>'`), one case (`deskcheck-fleet -Arguments 'run case <name>'`; `--suite <suite>` adds its
   suite's state) or the regression list (`deskcheck-fleet -Arguments 'run regression'`); same exit codes.
5. **The exit code is the verdict** - the table, not the wording of the fleet's `Result:` line (its "the suite
   failed" stands for a refusal too). One run; after 6, 70 or 71 at most one retry, which the report names.

   | Exit | Means | Do |
   | --- | --- | --- |
   | 0 | passed | report it |
   | 1 | a case failed, or the runner refused the run and printed why | triage (step 7), report, and stop: no fix, no second run |
   | 2 | usage error - the runner could not parse the arguments; no result | report it with the usage line it printed; it says nothing about the application. A usage exit from the notes' own run line (an older setup wrote it with a positional `run`, which the gate takes as its own) means the notes are old: say that `/deskcheck:lanes` renews them |
   | 4 | license refused - the runner checked the license key and refused the run before the application started | report the `license:` line it printed, which names what to fix; no retry, except a line that says the license service could not be reached: retry once a few minutes later and say so |
   | 5 | quota used up - the runner checked the license and the month's quota of test runs is used up; the run did not start | report the `license:` line it printed (the month's total, the limit, the date the count starts again); no retry |
   | 6 | not finished - no case failed, and the environment interrupted at least one (the screen was lost) | no product failure and no pass; report the unfinished cases with what interrupted them, retry once and say so |
   | 7 | wrong build - the application was not the build asked for, so no verdict of the run counts | report the rule it broke, from the report; no retry until the build is right |
   | 70 | no result - the run ended without a verdict (a time-out, a hang, a crash, a runner fault: its exit 3) | never a product failure; name the cause from the run's output (the guest console block or the infrastructure error), retry once and say so; report a second 70 as no result |
   | 71 | refused, nothing touched (no free lane, an unverifiable binary, a missing precondition) | fix the precondition it names, retry once; a second 71 is reported as refused. An application older than its sources: build it; `-AllowStaleExe` only when the developer means the older build. A file or folder refused for its owner or as a link (the message says "is owned by", "is a reparse point", "the owner of" or "has no owner"): report the message and stop, no retry. Never remove, rename or take over that path yourself: it may be another account's fleet |

6. **Report** the verdict, the run's `Result:` line and its provenance header (printed first; `provenance.txt`
   keeps it): the worktree, the branch, the commit (`head at run`), the exe and build SHA-256s (`exe sha256`,
   `build sha256`: the files pushed with it; for an exe pushed alone, not its `.build.json`),
   the lane (`vm`). `** STALE EXE **` is an older build: say so.
7. **Triage after exit 1** - read, never fix. The `Artifacts:` line of the run names its run folder; each case
   has a folder there, or in a run folder of the same name beside another feature's cases, with its
   `report.txt` and screenshots. `Failures:` in `report.txt` names the suite, case and step, the failed
   action, the window and control it acted on, and the screenshot taken at that point. Open that screenshot,
   and report what failed and what it shows; with no failed case, report the reason the runner printed.
   Whether the cause is the application, the test or the environment is the developer's call; the gate does
   not edit a test, the application or the environment, and it does not call a failure flaky.

## Running a command

In Claude Code, run each command as one line with the PowerShell tool, from the worktree that changed;
the line's exit code is the result (`$LASTEXITCODE` right after it, if the tool does not report it).
Where the notes give a path for `deskcheck` or `deskcheck-fleet`, put the path in its place, with the
call operator `&` before it. Through a fleet wrapper (the gate skill's step 2), the wrapper's path takes the
place of `deskcheck-fleet` in a run line, with `&` before it and the rest of the line unchanged; Health,
which the wrapper may not take, is the fleet entry's path the same way, with `-Health`, `-ProjectRoot`
and `-RunnerBin` added. A run takes up to its time-out: start it in the background and wait for the
completion notice instead of polling or sleeping. When nothing will wake you when a background command
ends (a headless session), keep the turn: start the run in the background, then wait in foreground
stretches shorter than the tool's time limit until its run record's `state` is `finished`. The fleet
writes that record as `<run-id>.json` in the `runs` folder of the worktree's `.deskcheck` folder; read
it with `ConvertFrom-Json`, never by matching its text. Yours is the newest whose `queued_at` (whole
seconds) is not earlier than the second you started the run, and its `state` goes `queued`, `started`,
`finished`. Its `exit_code` is the verdict (step 5's table). The fleet writes no record for an exit
before it knows the worktree: if the command has ended and no record of yours appeared, the command's
output and exit code are the result - report them. Never start the fleet entry as a new PowerShell
process through its -File switch when a parameter takes a list: -File passes the list as one string.
