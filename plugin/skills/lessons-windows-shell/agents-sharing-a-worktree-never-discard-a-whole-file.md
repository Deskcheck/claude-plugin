---
agent_step: windows-shell
last_verified: 2026-09-20
---

# Agents that share one worktree never discard a whole file

A reviewer's `git checkout -- <file>` restored a file that an implementer agent was editing in the same
worktree. A whole-file discard is silent, so the implementer could not tell its work was gone.

Fix: while several agents work in one worktree, nobody uses `git checkout --`, `git restore`, `git stash` or
`git reset` on a path. A mutation proof breaks the code with the Edit tool and restores it with the Edit tool,
and a reviewer reads its range with `git show` and `git diff` instead of changing the tree.
