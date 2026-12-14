---
agent_step: writing-a-test
last_verified: 2026-10-26
---

# An assertion is judged where it is written, and a failing one stops the case

An `assert` line is evaluated after the actions above it and before the action below it, with the same retry
window as the end of the case (up to a few seconds, in order, stopping at the first that does not hold). So a case
can assert a message and then dismiss it, or assert a form and then close it. Before Runner backlog RB-1 was closed,
every assertion was evaluated after the last action, whatever the written order: `assert X == 161`, an action, then
`assert X == 172` failed the first line with "expected 161, found 172".

A group written before an action that does not hold within the retry window stops the case there: no later action
runs, and the verdict ends `the case stopped there - K action lines and M assertions below it did not run`. Write
a mid-case assertion only for a state the case passes through and must prove; a mid-case assertion that reads a
state the next action has not caused yet waits out its whole window and then fails.

Fix: assert each intermediate state right after the action that causes it. A wizard can be asserted page by page
in one case. Chained cases in a `# shared-state: true` suite are still the way to name which stage failed in the
report.
