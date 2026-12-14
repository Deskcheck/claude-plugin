---
agent_step: before-a-run
last_verified: 2026-11-14
---

# Size `-TimeoutMinutes` to the whole run: a time-out ends it with no result, and the evidence says where it hung

A run cut by its time-out ends with exit 70 (no result), and that holds for the whole run, not only the
suite it was in. There is no resume; the next run starts again at the first suite. A time-out also looks
exactly like a hang or a lease collision, so read the evidence before you name it.

A cut run now leaves three things, so the cut costs less than it did (it once left screenshots and not a
single `report.txt`):

- `cut.txt` beside `provenance.txt`: `run cut by the fleet time-out after N minutes during case <case> (suite
  <suite>), <step>, step running for M s; cases after it did not run`, and `picture: guest-screen-at-cut.png`.
  The step can be one of the run's own phases too (`start and sign-in`, `plugin hook <Name>`, `recovery restart
  after the case failed`, `close and registry restore`, `writing the report`; after the last two the note ends
  `; every case had a verdict`). With no `now-running.json` it says `no case was running as
  far as the evidence shows (no now-running.json came home)`: a cut before the first case, or evidence the fetch
  did not bring home.
- `guest-screen-at-cut.png`: the guest's screen, taken before the guest task was stopped.
- A partial `report.txt` and `junit.xml` in the folder of the newest decided case: first line `RUN NOT FINISHED: <n>
  of <total> cases decided[, <k> more not run] (written after case <name>)`, verdict `Result: NOT FINISHED`. It holds the verdicts
  decided so far. It is never a pass: the run record and the negative-case check refuse it, and the suite timings skip it.

`now-running.json` in a case folder names the case and step the run was at (`start and sign-in`, `before action
2 (Click MainWindow.pnlView)`, `assertions`, `plugin hook <Name>`). A finished or crashed run deletes it, so one
left behind means a time-out, a lost run (`run lost: the host stopped watching it ...` in `cut.txt`) or a dropped
PowerShell Direct session; the last writes no `cut.txt`.

Before a long run, estimate its length from the last run of the same scope (a full gate grows with every
enrolment and can run for hours), and pass a time-out above it, with room for the push, the restore and
the evidence fetch:

```powershell
deskcheck-fleet -Arguments 'run enrolled' -TimeoutMinutes 180
```

The fleet's default is 120 minutes; a project wrapper may set less. Use the value the project's notes give
for the gate, and raise it when the gate has grown past it.
