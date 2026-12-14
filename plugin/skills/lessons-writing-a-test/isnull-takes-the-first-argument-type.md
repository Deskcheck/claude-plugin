---
agent_step: writing-a-test
last_verified: 2026-08-16
---

# In an `assert sql` on SQL Server, `ISNULL` takes its first argument's type

`ISNULL(MAX(col), '(none)')` on a `varchar(1)` column returns `'('`: the result is cut to the first
argument's length. An assertion that expects `(none)` then fails on a correct application.

Fix: cast the first argument (`ISNULL(CAST(MAX(col) AS varchar(20)), '(none)')`), or use `COALESCE`, which
takes the widest type of its arguments.
