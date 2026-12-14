---
agent_step: after-a-failed-run
last_verified: 2026-09-12
---

# A run that "never finishes" may have finished: a PowerShell `*>` log is UTF-16

A run started detached with `Start-Process powershell ... *> $log` writes its log in UTF-16, every
character followed by a NUL byte, so `grep "^Result:"` from Git Bash never matches. A watcher built on it
waits forever on a run that ended long ago. Measured: three times in one session, twice with the gate
finished and idle for over two hours. A line such as `EXITCODE=` appended after the redirect did not land
reliably either; `Result:`, written by the run itself, did.

Fix: strip the NULs before you search, give every watcher a wall-clock deadline that reports "still
running", and prefer the run record's `state` and `exit_code` (the gate skill) over the log. Is the run's
`Result:` line in the log?

<!-- check: git-bash; yes: "start\u0000\r\u0000\n\u0000R\u0000e\u0000s\u0000u\u0000l\u0000t\u0000:\u0000 \u0000\r\u0000\n\u0000"; no: "start\r\nstill running\r\n" -->
```bash
tr -d '\000' < <file> | grep -q '^Result:' && echo yes || echo no
```
