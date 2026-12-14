---
agent_step: adding-an-application
last_verified: 2026-09-21
---

# An open-check that sees nothing may be a stale file association

When the application opens a document with its default program and the file type's association has gone
stale, Windows raises its "Pick an app" window (`OpenWith.exe`) instead. Nothing opens, no viewer process
appears, and a modal wait scoped to the application's process reports no modal, because the picker belongs
to the shell. Each attempt adds another picker. The registry can look correct the whole time.

Check in one line before blaming the application:

```powershell
Get-Process OpenWith -ErrorAction SilentlyContinue | Select-Object Id, MainWindowTitle
```

Any row voids every open-measurement since the first one. Fix the association in the golden image (open one
file of the type, choose the program, tick "Always use this app"). Store apps such as Windows 11 Notepad and
Photos, and a program that opens the file as a tab in a running instance, start no new process, so "no such
process" proves nothing either.
