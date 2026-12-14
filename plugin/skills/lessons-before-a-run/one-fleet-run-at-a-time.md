---
agent_step: before-a-run
last_verified: 2026-09-28
---

# Start one fleet run at a time per session, and wait for it to end before the next

`max_running_vms` does not protect a second launch from your own session. Measured: a second fleet
run started while a long gate was going turned the gate's VM off one second later (Hyper-V-Worker event
18502, `'<vm>' was turned off`), and the gate ended with exit 70, `Artifacts: 0 file(s)` and
`The Hyper-V socket target process has ended`. The launcher that judged the lease saw a holder it took
for stranded and recovered the lane, as designed. Current fleet versions judge a lease by its holder
process, but lanes are shared with other sessions and with launchers of older versions, and every extra
lane takes host memory from the run already going.

So: one fleet run per session. Wait for the completion notice of the run you started before you launch
another, even onto another lane, even with free memory to spare. Before launching, look for lanes
already running:

```powershell
Get-VM | Where-Object State -eq 'Running'
```

A running lane you did not start means another session is using the fleet: wait for it rather than
race it. While your run goes (a full gate can take an hour or more), do work that needs no lane.
