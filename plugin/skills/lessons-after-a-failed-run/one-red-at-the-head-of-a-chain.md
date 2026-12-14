---
agent_step: after-a-failed-run
last_verified: 2026-09-22
---

# One red at the head of a shared-state chain is one failure, not a red suite

In a `# shared-state: true` suite every member starts from the state its predecessor leaves, so when one
fails the runner reports the rest not run: no restart can rebuild the state they need. That refusal is
right, but the headline overstates the damage. Measured: one occluded click in the chain's first case
reported the whole suite red, one failed and every other member not run.

Fix: in `report.txt`, find the first failed case of the chain and triage that one; count the members not
run as its consequence and say so in the report, rather than as failures of their own. Once the first
case is understood, re-run the suite to learn anything about the rest.
