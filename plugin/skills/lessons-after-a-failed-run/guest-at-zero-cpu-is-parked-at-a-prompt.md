---
agent_step: after-a-failed-run
last_verified: 2026-09-10
---

# A guest that is Running at 0% CPU with no heartbeat is parked at a prompt, not booting slowly

After a few hard power-offs of a cold-booted guest (`Stop-VM -TurnOff`, `Restart-VM`, a discarded saved
state), Windows stops on "It looks like Windows didn't load correctly" and waits for a key press forever.
PowerShell Direct never answers, so it looks like a slow boot. Measured: raising the boot budget from 6 to
20 minutes and adding a retry made it worse, since each turn-off retry is one more bad shutdown. A normal
run only restores a memory checkpoint and does not meet this; a tool that cold-boots a clone (a core-count
change, a re-take) does.

Tell the two apart in one command - a booting Windows burns CPU, a prompt does not:

```powershell
Get-VM <lane> | Select-Object State, CPUUsage, Uptime, Heartbeat
```

Running, 0%, minutes of uptime and `NoContact` is the prompt; the host can photograph the console
(`Msvm_VirtualSystemManagementService.GetVirtualSystemThumbnailImage`) to be certain. Recovery: one turn-off
and start clears it. Prevention: shut a cold-booted guest down gracefully (`shutdown /s` or `/r` inside
it, or `Stop-VM` without `-TurnOff` where the guest allows it), never with `Restart-VM`, which is a hard
reset and can also lose the guest's unsaved HKCU changes. Changing a lane is the person's call; report
what you saw.
