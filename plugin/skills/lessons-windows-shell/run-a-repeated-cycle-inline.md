---
agent_step: windows-shell
last_verified: 2026-10-04
---

# Run a repeated build-and-verify cycle inline, not as a chain of subagents

A cycle that repeats per item (investigate, plan, build, gate) ran as four chained subagents at about 3.5 to
4.6 hours per item, because each agent re-read the specification, reports and code and redid the setup. The
same cycle inline in one session was about twice as fast.

Fix: run such a cycle inline; use a subagent for a long unattended job (a gate run) or work that needs a clean
context, such as an independent review.
