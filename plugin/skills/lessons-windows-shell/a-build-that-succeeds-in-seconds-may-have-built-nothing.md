---
agent_step: windows-shell
last_verified: 2026-09-10
---

# A build that succeeds in two seconds may have built nothing

A Delphi Community Edition compiler prints "This version of the product does not support command line
compiling." and exits 0, so `msbuild` reports "Build succeeded, 0 Error(s)" in about two seconds and writes
no binary. A CI job pointed at it goes green having built nothing.

Fix: when a build reports success suspiciously fast, check which compiler ran (its full path in the build
log, or `where <compiler>`) and that the binary's time stamp changed. Treat a Community Edition install as
IDE-only.
