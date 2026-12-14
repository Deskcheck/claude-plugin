---
agent_step: adding-an-application
last_verified: 2026-10-24
---

# Put back a tracked file a build wrote; keep a git-ignored file the clone already had

The build script of a source build undoes what the application's own build left in the clone, so the next
build starts clean. Inno Setup's build runs `issig.bat embed`, which overwrites `def02.ispublickey`, a file
the upstream repository tracks. The script deleted every file the build wrote, so the restore removed a
tracked file and the clone no longer matched its tag. The same script then overwrote and deleted the
developer's own `compilesettings.bat`: upstream git-ignores it, so the clean-clone check never saw it, and
every working clone has one.

Keep a fixed list of the tracked files the build is known to change and put each back with its own
`git checkout HEAD -- <file>`, so one file that a later tag no longer tracks does not stop the others. For a
git-ignored file the build writes, keep a copy of the clone's own one outside the clone first and put it back
afterwards; delete it only when the clone had none. Then check that the clone has no real change (line
endings aside), not that `git status --porcelain` is empty.
