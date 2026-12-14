---
agent_step: windows-shell
last_verified: 2026-09-18
---

# EnterWorktree branches off the remote default branch and brings only tracked files

Claude Code's `EnterWorktree` creates a new branch off `origin/<default branch>`, not off local `HEAD`, and does
not check out an existing remote branch: when the work already has a branch, the worktree silently starts
without its commits. The new worktree holds only tracked files, so ignored local configuration (machine
settings, `*.local.*` files) is missing and tools that need it refuse.

Fix: say so when the work has a branch, and create that worktree yourself
(`git worktree add <path> --track -b <branch> origin/<branch>`) before entering it by path. Keep local
configuration a tool needs outside every checkout, where the tool can find it from any worktree.
