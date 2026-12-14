---
agent_step: after-a-failed-run
last_verified: 2026-09-25
---

# Exit 70 with no artifacts after the reset is a lease collision: infrastructure, never a verdict

The shape: the run gets through the push, the checkpoint restore and the guest preparation, then dies
within a minute with `The run never happened: ... The Hyper-V socket target process has ended`,
`Artifacts: 0 file(s)`, exit 70. It reads like a hang or a time-out, and it is neither: another launcher
took the same lane and reset it under the live run. Measured: three gate attempts in one afternoon, about
2.5 hours of fleet time, zero cases run, while short single-suite runs kept passing between collisions.

Diagnose from the host, in a few commands: `deskcheck-fleet -Health` names each busy lane's worktree and
pid; the `.lease` JSON files in the lease folder carry `WorktreePath`, `ProcessId` and `TakenUtc`; and
`Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-Hyper-V-Worker-Admin'}` shows event 18502
"was turned off" within a second or two of a launch, or event 3476 copies naming another worktree's files.
Judge by the run folder's time against the clock, not by the VM's uptime.

Fix: never delete another session's lease: the fleet reclaims a dead holder's lease itself and refuses
over a running VM. Wait until the other session's runs end (`-Health` shows no busy lane), retry, and
check that your lane's `.lease` exists while the run is in flight. After three attempts that die this way,
stop and ask the person for exclusive use of the fleet: a retry cannot win against a live competitor.
