---
agent_step: adding-an-application
last_verified: 2026-12-03
---

# Reserve a lane for guest work by holding its lease in one long-lived process

Work on a lane that is not a fleet run (preparing a guest, changing its cores, re-taking `golden-idle`)
takes no lease by itself, so the lane looks free and another session's run restores `golden-idle` under you;
in the gap between removing a checkpoint and taking the new one it even looks free with no checkpoint at
all. A lease claimed from a one-shot shell call is worse: the lease names its holder by process id and start
time, the shell exits, and the stale lease over a running VM blocks the lane for everyone.

Claim, renew and release the lease inside one long-lived script: `Request-GuiFleetLease`, then
`Start-GuiFleetLeaseHeartbeat` (or `Update-GuiFleetLease` in your poll loop), and `Remove-GuiFleetLease` in a
`finally`, with the claim inside the `try` so a throw cannot leak it. To run the fleet entry on the reserved
lane from that script, pass it a private `-LeaseDir`: it takes a lease of its own and would otherwise find the
lane busy. Its `max_running_vms` then counts only that folder, so keep other lanes quiet. Do not kill the
holder: its `finally` is what puts the lane back.

To run your own steps in the reserved lane, call `Invoke-GuiFleetLaneScript -Vm <lane> -Path <step>.ps1` from that
same script: it lets the lease of its own process through. Called from another process (another shell, while the
reserving script runs in the background) it finds the lane held and refuses (71).
