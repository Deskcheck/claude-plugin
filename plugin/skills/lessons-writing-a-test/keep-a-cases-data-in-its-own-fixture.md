---
agent_step: writing-a-test
last_verified: 2026-12-17
---

# Keep one case's data in its own fixture, never in a fixture other suites share

A fixture that several suites load is part of every case those suites run. Rows added there for one new
case change what the others see: a counter or a total over a whole table, the rows a grid lists and their
order, the next free document number. Measured: rows one new case needed were added to a fixture shared by
several suites, and another suite of 12 cases, green before, passed only 6, its failures in counts and
grids. Nothing in the new case or in its own suite failed, so the cause looked like a product defect.

Fix: put a case's data in a fixture of its own suite, or create it in the case's own steps; leave a shared
fixture to the data every suite of it needs. When a shared fixture must change, run every suite that loads it
before the change lands. An assertion that reads a whole table rather than the rows its case made breaks the
same way.
