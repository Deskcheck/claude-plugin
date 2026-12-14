---
agent_step: windows-shell
last_verified: 2026-10-24
---

# Run a batch file by its full path: the agent shell hides the current folder from cmd

The agent shell sets `NoDefaultCurrentDirectoryInExePath`, and with it set, cmd no longer searches the current
folder for a bare command name. `cmd /c compile.bat x64 ISIDE` run in the clone's folder then fails with
"'compile.bat' is not recognized", although the file is right there; on a developer's own console the same
line works. The same variable broke Boost's `bootstrap.bat` in the qBittorrent build.

Fix: run the batch file by its full path, quoted as a whole: `cmd /c ""<folder>\compile.bat" x64 ISIDE"`
(the outer quotes keep cmd from splitting the quoted path). When a third-party batch file calls its own
helpers by bare name, clear the variable for that call instead:
`$env:NoDefaultCurrentDirectoryInExePath = $null`.
