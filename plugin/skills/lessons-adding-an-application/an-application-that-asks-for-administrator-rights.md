---
agent_step: adding-an-application
last_verified: 2026-12-11
---

# An application whose manifest asks for administrator rights: declare it, do not rebuild the application

An exe whose manifest says `requestedExecutionLevel level="requireAdministrator"` cannot be started by a process
that is not elevated: Windows refuses the start with error 740 ("The requested operation requires elevation"), and
no window ever opens. Measured in the cold install dry run of 2026-12-10 with an open-source uninstaller built from
its sources: on the desktop it started only from a PowerShell window opened with "Run as administrator"; on a lane,
whose console account was a standard user, the run of its case ended NotRun with "requires elevation" (740).

Read the manifest before the first run: `deskcheck doctor` prints it on its `elevation` line, and warns when this
runner cannot start the exe with the rights it asks for.

- On the desktop, run the runner from an elevated PowerShell window.
- On the fleet, add `"gui_user": "administrator"` to `gui-tests/prerequisites.json` (schema 2), rebuild the golden
  image and make the lanes again: the console account goes into Administrators and the project's runs start with
  `RunLevel Highest`. A lane from an older golden refuses the run with exit 71 before the push.
- On a GitLab CI guest the runner, and so every job, starts unelevated from the console account's Startup folder:
  run `prepare-gui-guest.ps1 -Part Runner -Elevated` there, then log the console account on again. The account goes
  into Administrators and a logon task at the highest run level starts the runner in place of the shortcut; every
  job on that guest then runs elevated, so give such a project a guest of its own.

A test build with an `asInvoker` manifest starts too (the dry run's workaround), but it runs without the rights it
asks for, so what it does with them goes untested.
