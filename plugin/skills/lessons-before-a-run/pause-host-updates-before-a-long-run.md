---
agent_step: before-a-run
last_verified: 2026-09-10
---

# Pause Windows Update on the host before a long unattended fleet run

A host restart takes every running lane and its run with it. Measured: a long unattended series of fleet
runs was cut by a clean, planned restart of the host (`MoUsoCoreWorker.exe`, then `TrustedInstaller.exe`
installing updates) - no crash event, no event 6008, no Kernel-Power 41, and the run's lease had been
renewed 26 seconds before. Nothing in the run's output says why it ended.

Before a run you will leave alone for hours, pause updates on the host (Settings, Windows Update, Pause
updates), or ask the test author to, and check that no restart is already pending:

```powershell
Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired'
```

`True` means a restart is waiting: settle it before the run, not during it.
