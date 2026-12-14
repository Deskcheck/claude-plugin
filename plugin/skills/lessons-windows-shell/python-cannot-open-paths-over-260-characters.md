---
agent_step: windows-shell
last_verified: 2026-09-19
---

# Python cannot open a path longer than 260 characters

Git Bash lists the file, and Python raises `FileNotFoundError` on the same path, relative or absolute: a
277-character path under a deep run-artifacts folder of a worktree. Python uses the Win32 API, where
`MAX_PATH` binds unless long paths are enabled; Git Bash does not.

Fix: prefix the absolute, backslash-separated path with `\\?\` (in a Python literal, `'\\\\?\\' + p`); forward
slashes are not accepted after the prefix. Keep artifact paths short when you choose folder names.
