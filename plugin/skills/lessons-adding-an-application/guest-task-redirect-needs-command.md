---
agent_step: adding-an-application
last_verified: 2026-09-18
---

# In a guest scheduled task, redirect inside `-Command`, never after `-File`

`powershell.exe -File script.ps1 *> log` writes no log and still exits 0: under `-File` nothing parses `*>`,
so the words reach the script as arguments. The task reports `LastTaskResult = 0` and an empty result, which
reads exactly like a script that ran and printed nothing.

Let PowerShell itself redirect:

```powershell
powershell.exe -NoProfile -Command "& 'C:\deskcheck-run\probe.ps1' *> 'C:\deskcheck-run\probe.log'"
```

The fleet's `run-in-guest-session1.ps1` already builds this form (as `-EncodedCommand`); the trap bites a
task you register yourself while preparing a guest.
