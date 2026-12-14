---
agent_step: windows-shell
last_verified: 2026-10-20
---

# Redirecting a native program's stderr in Windows PowerShell can fake a failure

In Windows PowerShell 5.1, `2>&1` on a native program wraps each stderr line in an error record and sets `$?`
to false even when the program exits 0. Under `$ErrorActionPreference = 'Stop'`, even `2>$null` throws: `git
rev-parse --verify <missing ref> 2>$null` raised a `RemoteException` instead of returning with
`$LASTEXITCODE` 1 (measured 2026-10-20).

Fix: do not redirect a native program's stderr inside PowerShell; read `$LASTEXITCODE` after the call. When a
check must stay quiet, lower `$ErrorActionPreference` to `'Continue'` around that one call, or run it through
`cmd /c "... 2>nul"`.
