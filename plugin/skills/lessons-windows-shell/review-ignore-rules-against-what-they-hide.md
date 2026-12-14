---
agent_step: windows-shell
last_verified: 2026-10-16
---

# Review ignore rules against what they hide

A broad `.gitignore` pattern silently drops a whole class of new files, and files that were already tracked
stay tracked, which hides the gap until someone adds a new one.

Fix: after changing ignore rules, list what they now ignore (`git status --ignored`,
`git check-ignore -v <file>`) and look for source files in it.
