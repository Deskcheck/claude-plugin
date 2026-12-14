---
agent_step: windows-shell
last_verified: 2026-10-20
---

# In cmd, `if not exist X echo msg & exit /b 1` is correct

In a batch file, `&` inside an `if` body belongs to the body, so `exit /b 1` runs only when the condition is
true (measured 2026-10-20: with the file missing it printed the message and exited 1; with it present it
went on). Reviewers flag the line as a bug and "fix" it into wrong code.

Fix: leave it as it is.
