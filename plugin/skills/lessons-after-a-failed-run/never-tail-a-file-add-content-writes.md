---
agent_step: after-a-failed-run
last_verified: 2026-10-18
---

# Never `tail -f` a log that a PowerShell script writes with `Add-Content`

`Add-Content` opens the file for each line, and fails with an `IOException` while another process holds it
open, so a `tail -f` (or a Monitor that follows the file) can kill the script it is watching. Measured: a
probe that logged Hyper-V answers beside a fleet run died on a locked write while a `tail -f` followed its
log, and the window it was meant to measure - the run's push into the guest - went unrecorded, so the
measurement had to be made again.

Fix: poll such a log instead of following it: read it whole at intervals (`Get-Content <file> -Tail 20`, or
`tail -n 20 <file>`, each call closing it again). A diagnostic script that you write yourself should open its
log with a shared-read stream, or write each line with a retry.
