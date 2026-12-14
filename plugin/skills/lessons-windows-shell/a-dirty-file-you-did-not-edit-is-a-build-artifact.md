---
agent_step: windows-shell
last_verified: 2026-08-29
---

# In a worktree, a dirty tracked file you did not edit is a build artifact

A worktree starts as a clean checkout, so a tracked file that is modified but that you did not edit came from
a build. A Delphi resource file whose build number the build bumps changes exactly 4 bytes on every build; the
tell in `git diff --stat` is an unchanged size. Staged by mistake, it rides into the change as an unexplained
diff.

Fix: before staging, compare your dirty list with the main checkout's (`git status --short` in both). Dirty
here and clean there is generated: never stage it; restore it in your own worktree only.
