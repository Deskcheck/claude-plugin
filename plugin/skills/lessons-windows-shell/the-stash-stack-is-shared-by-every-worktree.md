---
agent_step: windows-shell
last_verified: 2026-10-20
---

# The git stash stack is shared by every worktree of a repository

`git stash` entries live in the repository, not in the worktree, so every worktree and every other agent
session sees one stack. A bare `git stash pop` can pop another session's changes into your tree.

Fix: prefer a temporary work-in-progress commit. If you must stash, `git stash push -u -m "<unique tag>"`,
note your entry's hash (`git stash list --format='%H %gs'`), restore with `git stash apply <hash>`, and drop
the entry after finding its current `stash@{n}` by its tag.
