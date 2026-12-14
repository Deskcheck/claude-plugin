---
agent_step: windows-shell
last_verified: 2026-09-25
---

# A proof that copies a file elsewhere must copy it back

A mutation proof copied a module to another path to run it there and did not restore it. The fixed copy
overwrote a file of the test framework's own install, which then broke every test file, and the unfixed copy
was the one committed: the commit's message reported green tests from an install that no longer had them.

Fix: before you commit after such a proof, re-read the file, run `git diff` on it, and hash the tool files
you touched (`Get-FileHash`).
