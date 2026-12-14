---
agent_step: windows-shell
last_verified: 2026-09-26
---

# One unbalanced quote in a script read from stdin swallows the rest, and the job exits 0

A CI runner whose shell is Windows PowerShell reads the job's script from stdin. One unbalanced `'` in a line
(an apostrophe in an `echo`) swallowed every later line, and the job exited 0: 135 runs of a test job were
green for a week without running a test. `powershell -Command - < file` reproduces it locally.

Fix: keep apostrophes out of CI script lines, and read the job log for the expected output (a test count),
not only the job's colour.
