---
agent_step: writing-a-test
last_verified: 2026-09-11
---

# Resolve a merge conflict in a list file as a union, never a choice

`enrolment`, `regression`, `messages` and `interruptions` grow by appends, so two branches that each add a
line collide by nature. Taking one side silently drops the other side's suites or entries: the gate then
runs fewer suites, or a case names a message the file no longer holds.

Fix: keep both sides' lines - the other branch's renames plus your own additions, in the positions where
they were measured green. Then check the order rules: a suite in a shared-state chain expects the state its
predecessor leaves, while a suite that declares its own fixture, or whose members all declare
`# fresh-preparation: true`, inherits nothing. Run the gate after the merge; a clean merge is not a passing
one.
