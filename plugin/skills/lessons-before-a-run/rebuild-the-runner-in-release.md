---
agent_step: before-a-run
last_verified: 2026-11-29
---

# Rebuild the runner, and any project plugin, in Release before a fleet run

The lane runs the Release runner the fleet pushes from `-RunnerBin` (`...\bin\Release\net9.0-windows`).
`dotnet build` and `dotnet test` without `-c` build Debug, which the lane never runs, so after a change to
runner or plugin code the run executes the last Release build on disk. `deskcheck --version` prints the
same number for every build of a version. The fleet refuses (71) a runner under `-RunnerBin`
whose project (a `.csproj` beside the bin) or a project it references has a build file newer than its
Release build, naming the build command; `-Health` only warns (`runner : stale`). A runner with no
`.csproj` beside its bin, and every project plugin, is still not checked. The check guesses the build's
inputs from file kinds: a file the project excludes (`Compile Remove`, a `.xaml` without WPF, a reference
under a false `Condition`) can keep the refusal after the build, which then says to delete the `Release`
folder and build again; a reference through `$(...)` and sources copied with their old times are missed.
Measured: a sign-in change came
back all green from a Release runner built nine hours earlier; the only tell was a log line describing
behaviour the change had removed. An older runner can also die before the first case on a file format it
does not know yet (exit 1, `Artifacts: 0 file(s)`).

Before a run on a tree you have changed, or have not run from recently, build both in Release:

```powershell
dotnet build <runner project> -c Release
dotnet build <project plugin> -c Release
```

The fleet reads its settings through that runner too: an unbuilt one makes `-Health` warn and a run
refuse with 71.
