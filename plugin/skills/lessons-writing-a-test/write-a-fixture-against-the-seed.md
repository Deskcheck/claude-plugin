---
agent_step: writing-a-test
last_verified: 2026-09-12
---

# Write a fixture against the seed the run restores, never against a local database

The run restores the project's seed into the reserved database before it prepares a suite. A local database
of the same name is a working copy that past runs have changed. Measured: a local copy and the seed
disagreed on four tables (2 rows against 0, 15 against 13), and two fleet runs refused a fixture on its own
`verify` lines. Keys from identity columns are accidents of how that copy was built.

Fix: write a fixture as a shape. Derive keys inside the statement from a row the seed is known to carry,
found by its business number rather than its identity value, and write `verify` lines that join rather than
count a number that happened to be there. Try a new fixture against a copy of the seed restored into a
scratch database, inside a transaction you roll back: seconds, and it catches what the fleet would.
