---
agent_step: before-a-run
last_verified: 2026-09-25
---

# Derive the expected case count before the gate, from the enrolment and the suites

A gate that silently ran only part of its cases can still end with a passing summary line, and a count
copied from a plan or a ledger is no check: measured, both a plan and a ledger named counts that matched
no gate they described. A suite whose cases never reached the lane reports zero cases, which reads as an
empty suite, not as an error.

Before the run, sum it: `gui-tests/enrolment` names the enrolled suites (`gui-tests/regression` the
regression list), and each `gui-tests/suites/<name>.suite` lists its cases, one per line after the
declarations. After the run, count the case folders with a `report.txt` for that run and compare. A run
files its evidence in the run folder beside each case's tests, so one gate can be split over several
folders of the same run name: count all of them. A short count is a finding, whatever the summary says.
