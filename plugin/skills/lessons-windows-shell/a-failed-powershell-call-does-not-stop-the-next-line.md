---
agent_step: windows-shell
last_verified: 2026-09-21
---

# A failed PowerShell call does not stop the next line

A .NET method call that throws (for example `$rx.Replace(...)` with no matching overload) leaves its variable
`$null`, and the next line still runs: `[IO.File]::WriteAllText($path, $t2)` then wrote a 0-byte file over a
620 kB source file. The build that followed failed on the empty file and read like a build problem.
`$ErrorActionPreference = 'Stop'` is scope-local, so a setting at the top of the script does not reach a
function that sets its own.

Python is safer but not safe: `open(p, 'wb').write(b + text)` truncates the file before the `TypeError` in
the expression fires, and the traceback never names the file.

Fix: do text surgery in Python; build and check the complete new content first (an anchor was found, the size
is plausible), then write it to a temporary file and `os.replace` it over the target. In PowerShell, use
`-ErrorAction Stop` inside `try`, and guard every write on the value it writes.
