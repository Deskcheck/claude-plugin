---
agent_step: before-a-run
last_verified: 2026-12-09
---

# Check which build of the application the lane will run, by its hash

The fleet pushes whatever exe sits at the project's `[app] exe` path, and that file is usually git-ignored.
Another session building into the same tree, or a build from before your change, leaves a different exe
there while `git status` stays clean. Measured: a sizing failure was reported against one branch when the
exe in the lane had been built by a parallel session from another branch. A marker string in the exe (the
adapter's, an instrumentation symbol) proves the build is instrumented, not which branch built it.

Before the run, build the application from this worktree and take its hash:

```powershell
Get-FileHash <app exe> -Algorithm SHA256
```

After the run, compare it with the provenance header's `exe sha256` line. A different hash means the
result describes another build: say so, rebuild, and run again. A .NET exe is a launcher that a rebuild
often leaves unchanged, so the `build sha256` line below it, one hash over the files pushed with the
exe (for an exe pushed alone, not its `.build.json`), is the one that tells two builds apart; keep it with the result. A run refused (exit 71) because the
build changed after the header named it met a rebuild that was still running: let it finish, then run
again. Where the project's fleet wrapper names the application's sources (`-SourceDir`, `-SourceFilter`),
the fleet refuses (71) a build older than the newest source file before it takes a lane, and names both:
build the application and run again. Refused again after a build, the wrapper's `-BuildFile` misses a
file the build writes, or its `-SourceDir` names sources of something else: say so and put the wrapper
right (the `lanes` skill). Never pass `-AllowStaleExe` to get past that refusal; it is for a run of an
older build the developer asked for, and the header then carries a `** STALE EXE **` line: say so with
the result. A wrapper that names no sources compares nothing. A symbol only your branch has (a renamed
control, a version constant) is a second check when the hash alone cannot tell the builds apart.
