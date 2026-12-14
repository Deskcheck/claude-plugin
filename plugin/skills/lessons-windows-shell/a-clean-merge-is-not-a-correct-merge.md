---
agent_step: windows-shell
last_verified: 2026-09-22
---

# A clean merge is not a correct merge: build and test what the merge touched

A file merged with no conflict and did not compile: the other side had added a required parameter to a method
it called. Another merge was declared verified by a build that never compiled the riskiest file, because that
file sat behind a compiler define the plain build does not set. And a red test after a merge was older than the
merge.

Fix: after a merge, list what the incoming commits changed (`git diff --name-only <old base> <new base>`),
build every configuration that compiles those files, and run the tests. Before you fix a red one, find which
side owns it: `git merge-base --is-ancestor <commit that added it> <branch>`.
