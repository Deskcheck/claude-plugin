---
agent_step: after-a-failed-run
last_verified: 2026-09-17
---

# A checkpoint restore that ran out of disk leaves the clone broken after the space is freed

Each run's differencing disk grows the clone's files, so a long series of runs can fill the host disk
that holds the clones. A restore that hits the full disk fails with Hyper-V VMMS event 18440 "Import task
failed to copy file ... There is not enough space on the disk (0x80070070)". From then on every restore
of that clone fails, even once the space is free, now copying the runtime-state file to an empty path:
`... to '': The system cannot find the path specified (0x80070003)`. Measured: every clone hit was broken
this way, and `-Health` still reported each one `Off` with its checkpoint present - it checks state,
checkpoint, guest services and lease, not disk space or whether a restore works.

Diagnose: `Get-WinEvent -LogName Microsoft-Windows-Hyper-V-VMMS-Admin` for 18440, and compare the clone's
`Virtual Machines` folder with a healthy clone's (the healthy one has a `.VMRS` file beside its `.vmcx`). Fix:
retrying the run or the restore changes nothing. The repair is a host change for the person: with the VM Off
and no lease, `Remove-VM`, delete the clone's folder, re-create it with `clone-gui-vm.ps1`. Keep about 40 GB
free on that disk (`Get-PSDrive`) before a series of runs. A clone made by hand gets no project step
(`gui-tests/fleet/new-lanes.ps1`, a seed refresh, for one): run `/deskcheck:lanes` again, or the Write command
its step 6 gives, before the lane's first run.
