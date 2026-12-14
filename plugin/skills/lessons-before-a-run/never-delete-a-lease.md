---
agent_step: before-a-run
last_verified: 2026-09-22
---

# Never delete a lease file by hand, yours or another session's

A lease (`<vm>.lease` in the fleet's lease folder, `%ProgramData%\Deskcheck\leases` unless the project
names another) is JSON naming the holder: `WorktreePath`, `ProcessId`, `ProcessStart`, `TakenUtc`,
`RenewedUtc`. When a run is refused because a lane is held, it is tempting to delete the file and go.
Do not: a lease whose holder process is alive is a run in flight, and removing it hands that lane to the
next launcher, which restores the checkpoint under the live run.

The fleet reclaims a stale lease itself once its holder's process identity is gone (`Reclaiming the
stale lease on <vm> from '<worktree>'`), and a stale lease over a running VM is reported as busy, not
turned off. Read the leases to see who holds a lane, then wait:

```powershell
deskcheck-fleet -Health
```

```powershell
Get-ChildItem "$env:ProgramData\Deskcheck\leases\*.lease" | ForEach-Object { Get-Content $_ -Raw }
Get-Process -Id <ProcessId>
```

A lease you believe is leaked and the fleet will not reclaim is a question for the test author, never a
file to remove.
