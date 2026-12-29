---
agent_step: before-a-run
last_verified: 2026-12-17
---

# A test database overwritten by hand has lost its marker: the developer runs `deskcheck db adopt`

The runner restores the seed only over a database that carries its marker (on SQL Server an extended property
of the database, on other engines a comment or a file beside it). The runner writes the marker after each of
its own restores. A database restored, copied or recreated by hand under the reserved name - from a backup, a
client's copy or a script - has no marker, so the next `prepare` or run refuses to restore over it. That
refusal is the guard that keeps a developer's own data safe, not a fault.

Measured: after a test database was overwritten by hand, the next run was refused at the restore until the
database was claimed again.

Fix: when the data in that database may be lost, the developer runs `deskcheck db adopt` once, in a PowerShell
window of their own opened in the project folder (`--database <name>` with several databases). Never run it
yourself: it is a person's step, and the runner refuses it from an agent. Never write the marker by hand and
never point the project at another database to get past the refusal. For fresh test data, let `prepare`
restore the seed instead of restoring the database by hand.
