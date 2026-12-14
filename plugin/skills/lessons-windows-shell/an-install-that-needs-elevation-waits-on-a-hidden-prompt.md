---
agent_step: windows-shell
last_verified: 2026-10-19
---

# An install that needs elevation fails or waits on a prompt nobody sees

An installer run from the agent's shell without elevation failed with its own code (Visual Studio's installer:
exit 5007), and a retry that asked for elevation waited on a UAC prompt that never reached the screen until it
was cancelled hours later. An administrator account in an agent shell still runs with a filtered token.

Fix: hand an elevated step to the developer as a script to run in an elevated window. For an installer that
can install per user, `set __COMPAT_LAYER=RunAsInvoker` before starting it runs it without elevation.
