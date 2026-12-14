---
agent_step: adding-an-application
last_verified: 2026-10-19
---

# A test build adds the adapter under a define; it never removes a module the application ships with

An in-app adapter needs a line in the application's source. In Delphi no compiler switch forces a unit into a
program, so `Deskcheck.Locator` (and any registration unit of yours) goes into the `.dpr` `uses` clause inside
`{$IFDEF DESKCHECK}`; in WPF the package reference and `DeskcheckWpf.Start()` go under the `DESKCHECK`
constant. For an application you do not own, that is a patch your build script applies.

The patch only adds. Do not patch out a module the application needs to build, such as an exception-reporting
library: the build under test would then differ from the one users run (its error dialogs, its startup).
Install the missing module as a build dependency instead, and keep everything the patch adds inside the
define, so a build without it contains no adapter.
