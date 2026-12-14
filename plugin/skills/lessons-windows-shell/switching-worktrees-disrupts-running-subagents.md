---
agent_step: windows-shell
last_verified: 2026-09-11
---

# Switching worktrees while a subagent works disrupts it

A session and its subagents share one worktree binding. While the parent entered other worktrees, a running
subagent's shell calls were refused, each time naming the worktree the parent had entered last, and it spent
minutes chasing the binding back. A detached background run was not affected.

Fix: do the worktree switching before or after a subagent's active phase, not during it.
