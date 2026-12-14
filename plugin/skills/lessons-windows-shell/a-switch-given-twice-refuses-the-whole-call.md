---
agent_step: windows-shell
last_verified: 2026-11-01
---

# A switch given twice makes PowerShell refuse the whole call

A switch or a parameter given twice on one command line makes PowerShell refuse the call before the script
runs: "Cannot bind parameter because parameter 'FailIfBusy' is specified more than once", exit 1, and nothing
else happens - no run starts and no run record is written. Measured on 2026-11-01 with `deskcheck-fleet.ps1`:
the project's settings already passed `-FailIfBusy`, and the line built from them added it a second time. Exit
1 is also the runner's "the suite failed", so the refusal can be read as a failed suite.

Fix: before you add a flag to a line built from someone's settings (a project's notes, a wrapper's defaults),
check that the settings do not pass it already, and add it only when they do not.
