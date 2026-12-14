---
agent_step: after-a-failed-run
last_verified: 2026-09-22
---

# Exit 70 with "Could not find file ...\<lane>.lease" is a claim race: re-run it

When another worktree's run is finishing on a lane, a new run can claim that same lane and then die with
exit 70 and `The run never happened: ... Could not find file '<lease dir>\<lane>.lease'`: the departing
run's cleanup deleted the lease after the new run had claimed it. It is a race, not a stale lease, and
nothing is left behind, because the guest was not started yet. Measured: `-Health` a moment later showed
every lane free and healthy, and the retry was clean.

Fix: run `deskcheck-fleet -Health`, then re-run, naming a lane it shows idle
(`deskcheck-fleet -Vm <lane> -Arguments 'run suite <name>'`). When you read a lease to see who holds it,
read its `ProcessId` field as JSON (`Get-Content -Raw <file> | ConvertFrom-Json`), never "the digits in
the file": a regex picks up a number from the worktree path and "proves" a live holder dead.
