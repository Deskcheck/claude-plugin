---
agent_step: writing-a-test
last_verified: 2026-10-15
---

# Write a project's authoring trap into its notes file, not into agent memory

An agent's memory lives on one machine for one user: another developer, or their agent, never sees it.
Measured: a project's GUI traps lived in one machine's memory while colleagues started writing cases, and
the written guide that held a few of them was opened in about one case-writing session in a hundred.

Fix: write a trap you met while writing a test into the project's notes file - the file `agent.notes` names
in `deskcheck config --resolved --json`, which the new-test-case and gate skills read before anything else -
under a heading such as "Authoring traps" or "Reading a red run". Keep at most a pointer in memory.
