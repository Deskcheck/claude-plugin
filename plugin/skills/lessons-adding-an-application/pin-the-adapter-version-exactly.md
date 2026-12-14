---
agent_step: adding-an-application
last_verified: 2026-10-17
---

# Pin the in-app adapter package to one exact version

A floating reference such as `0.1.0-*` (or `0.1.0-local.*`) resolved to a stable `0.1.0` from a feed rather
than to the local build you packed, and a restore that had nothing new to do kept the old adapter in the
build. The application then ran an adapter that was not the one under test, and nothing failed.

Reference the adapter with NuGet's exact-version brackets, for example
`VersionOverride="[$(DeskcheckVersion)]"`, with no floating-version switch, and read the adapter version and
build the application reports at its first run (the runner's `hello` names it) before trusting a result.
