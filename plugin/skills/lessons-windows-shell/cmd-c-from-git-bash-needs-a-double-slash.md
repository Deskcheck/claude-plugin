---
agent_step: windows-shell
last_verified: 2026-08-05
---

# From Git Bash, cmd /C is rewritten into a path; an empty build log is a failed call

Git Bash rewrites the `/C` of `cmd /C ...` into a Windows path, so cmd starts interactively instead of running
the command. The output is the Windows version banner and a prompt, the exit code is 0, and a build "succeeds"
having built nothing. Inline quoting of a path with spaces through Bash and then cmd did not survive either.

Fix: run Windows build commands from the PowerShell tool. From Bash, write `cmd //C` (the doubled slash
survives the path conversion) and put the commands (`call <env>.bat`, `cd /d`, the build) in a scratch
`.bat` file. Always look for the build tool's own success line (for MSBuild, `0 Error(s)`) in the output: an
empty build log is a failed call, not a clean build.
