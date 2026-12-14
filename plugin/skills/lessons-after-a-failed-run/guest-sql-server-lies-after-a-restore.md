---
agent_step: after-a-failed-run
last_verified: 2026-11-13
---

# Every case not run on a database error right after a restore: the guest's SQL Server is a zombie

SQL Server inside a guest does not survive a checkpoint restore, and reports itself healthy: the service
reads Running, the process is alive, its port still shows as listening, and every connection is refused,
because the socket is left over from before the network adapter re-attached. Measured: it fails at once
after a restore and still fails 30 s later. Untreated, a whole suite is reported not run with a database
connection error, which reads as a broken database or a broken branch.

The fleet repairs this before a suite starts - it restarts the service of each SQL Server the project
names (`[database] instance` when its provider is `sqlserver`, and each `[databases.<name>]` block on
`sqlserver`) and proves a real connection (one `sql` line per server reads `<name> (<instance>) re-bound and
answering after <n> s`, or `answering, but a restart failed (<service>: <why>)`). A project with no SQL Server database gets one line instead: `skipped - the project
declares no database`, or `skipped - no SQL Server database (<name>: <engine>, ...)`.

A MariaDB, PostgreSQL or Firebird server gets the same treatment on its own line after the `sql` line, named by
its engine and the databases on it: `mariadb     : [database] (localhost:3306) <service> restarted and answering
after <n> s` - its services restarted, then a TCP connect to its host and port. `answering, but a restart failed
(<service>: <why>)` means the port answered while a restart failed. A server that never answers ends the run 70
before a suite starts, naming the engine; "the repair ... could not run in the guest" is a PowerShell Direct fault,
not the server; a run with no result because "the guest's runner could not check its databases" is the runner's own
fault, not the project. Which servers, which services and on which host is the guest runner's answer (`db check --json`),
so a run refused 71 by "the guest's runner would refuse the project's databases" names the key to fix in the lane's
local file - nothing ran.

Fix: when a run's cases fail or are not run on database connection errors, read the run's `sql` lines
first. `skipped` while the application uses a SQL Server in the guest means the project's configuration
declares no SQL Server database: a question for the person, not a defect in the branch.
