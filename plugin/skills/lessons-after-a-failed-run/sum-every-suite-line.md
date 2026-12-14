---
agent_step: after-a-failed-run
last_verified: 2026-09-10
---

# Count a run's cases by summing every suite line, from a report written after you started

Two parsing slips give plausible, wrong numbers. `run enrolled` prints one
`<suite> — <n> passed, <n> failed, <n> not run` line per suite, so a single match reads the first suite
and files it as the whole gate (measured: about a quarter of the gate's cases reported as all of them).
And "the newest `report.txt`" hands back the previous run's report when this run died without writing
one, filing a full pass under a run that produced nothing.

Fix: the exit code (or the run record's `exit_code`) is the verdict; counts only describe it. When you
count, sum every match (`[regex]::Matches` with `(\d+) passed, (\d+) failed, (\d+) not run`), and take a
time stamp before the launch and accept only a report written after it. No such report means no result,
whatever an older report says.
