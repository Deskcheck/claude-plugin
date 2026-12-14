---
agent_step: windows-shell
last_verified: 2026-09-22
---

# "Could not create output file" for an exe means the exe is running

A linker error such as `F2039: Could not create output file '<app>.exe'` appears when the application, or an
IDE, holds the exe open. The compile already succeeded; nothing in the code is wrong.

Fix: check for the running process (`Get-Process <app>`) and do not kill it (the developer may be in the
middle of a test). Ask them to close it, or build to another output folder (for a Delphi project,
`/p:DCC_ExeOutput=<scratch folder>`) to get a full build and link without touching the running exe.
