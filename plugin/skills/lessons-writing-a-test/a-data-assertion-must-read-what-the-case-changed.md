---
agent_step: writing-a-test
last_verified: 2026-09-11
---

# A case's data assertion must read what the case changed

A rule that "every case has an `assert sql`" is met by a tautology such as `assert sql "SELECT 1" == 1`,
and that case passes whatever the application does. Measured: a committed case whose only assertion was a
tautology turned the project's tree test (every case must assert on data read from a table) red after a
merge, and the red was first blamed on the merge.

Fix: the data assertion reads the table and row the scenario changes, with the value they must hold after
it. One assertion that can fail on a broken application is worth more than several that cannot.
