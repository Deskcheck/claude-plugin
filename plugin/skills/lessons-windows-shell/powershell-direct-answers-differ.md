---
agent_step: windows-shell
last_verified: 2026-09-21
---

# Over PowerShell Direct, some cmdlets answer nothing

Over PowerShell Direct (`Invoke-Command -VMName`), `Get-ScheduledTaskInfo` for a task registered moments
earlier returns nothing, so `.LastRunTime` on it throws "You cannot call a method on a null-valued
expression", and under `-ErrorAction Stop` that error is reported against the whole `Invoke-Command`. The
output of `Select-String` came back blank over remoting as well.

Fix: poll `Get-ScheduledTask -ErrorAction SilentlyContinue` inside `try`/`catch` until the task is there,
and turn formatted output into strings in the guest (`| Out-String`, or `[string]` on each match) before it
crosses the remoting boundary.
