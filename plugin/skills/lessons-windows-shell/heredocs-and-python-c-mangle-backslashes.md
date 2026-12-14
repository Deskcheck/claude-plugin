---
agent_step: windows-shell
last_verified: 2026-08-23
---

# Do not pass a non-trivial script through a heredoc or python -c

Through the agent's Bash tool, backslash sequences (`\\`, `\t`, `\uXXXX`) and backticks are changed before
the interpreter sees them. A Python `replace` then matches nothing and the script still prints its own
"replaced 2"; a backtick inside `python -c "..."` became an empty command substitution and deleted text; a
Windows path such as `...\20.0\bin\rsvars.bat` was written with `\20`, `\b` and `\r` consumed as escapes,
leaving control bytes in the file. Long quoted heredocs with ordinary apostrophes have also failed to parse.

Fix: write the script to a scratch file with the Write tool and run the file. Keep heredocs and `python -c` for
short text without escapes, and verify an edit by reading the changed line back, not by the script's report.
