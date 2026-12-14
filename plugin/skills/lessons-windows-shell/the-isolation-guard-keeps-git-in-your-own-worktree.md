---
agent_step: windows-shell
last_verified: 2026-10-14
---

# A worktree-isolated session runs git only in its own worktree

In a worktree-isolated session, git aimed at another worktree (`git -C <sibling>`, a `cd` into it, a command
too complex for the guard to verify) is refused, and the permission classifier separately refuses writes into
a sibling worktree. So a session can merge only into its own branch, and subagents launched for a
multi-worktree sweep were all refused at their first command. What the guard allows has changed between
versions.

Fix: the parent session enters each worktree (`EnterWorktree` with its path) and runs plain one-line git
commands there; do not delegate a multi-worktree sweep to subagents. Read-only questions about another branch
work from your own worktree: `git log A..B`, `git show <branch>:<path>`, and
`git merge-tree --write-tree --name-only <branch> <base>` (a clean dry-run merge lists no conflicted paths).
One cheap probe in the target worktree settles what the current version allows.
