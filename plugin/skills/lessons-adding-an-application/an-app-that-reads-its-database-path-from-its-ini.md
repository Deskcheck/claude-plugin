---
agent_step: adding-an-application
last_verified: 2026-11-29
---

# An application that reads its database path from its own INI file opens the test copy through an alias

Deskcheck resets the embedded Firebird file that `[database] instance` names, relative to `[app] folder`, and
hands that path to the application only on its start line (`{database.instance}` in `[app] args`,
`{database.file}` in a named block's `app_args`). An application that takes no database argument and reads the
path from its own INI file (a `Path=` key under a section such as `[Database]`) opens whatever that INI says:
on the developer's machine an absolute path, on a lane a path that does not exist there.

For Firebird 3.0 or later, point the INI at a Firebird alias instead of a file, and define the alias beside
the engine, relative to itself:

- the INI, inside `[app] folder` (an INI in the user profile reaches no lane): `Path=<alias>`, e.g.
  `Path=app-deskcheck`. Note the old value first.
- `databases.conf` in the folder of the `fbclient.dll` the application loads (the embedded engine's root,
  unless the `FIREBIRD` variable is set): add the line `app-deskcheck = $(this)/deskcheck-db/app-test.fdb`;
  never replace the file, it may hold the application's other aliases. `$(this)` is the folder of
  `databases.conf`.
- `deskcheck.toml` `[database]`: `instance = 'deskcheck-db\app-test.fdb'`, `seed =
  '<folder>\deskcheck-db\<seed>.fdb'` (inside `[app] folder`, so the push carries it), and no `instance` for
  this block in `deskcheck.local.toml` (that file wins on its machine, and the doctor does not see the alias).

The alias and `instance` name the same file only when the exe and `fbclient.dll` sit directly in `[app] folder`;
otherwise write `instance` with the subfolder. Firebird 2.5 (`aliases.conf`) has no `$(this)`: there the INI
needs a path the application resolves itself.

Before the first edit, ask the developer: the INI that holds the alias is the one their own runs read, and every
reset replaces that file with the seed. When they use that folder day to day, use a test copy of the build
folder as `[app] folder`. Do not commit the INI change or `databases.conf` unless the developer says so (the push
takes the working folder, not the repository); keep `deskcheck-db/` out of git.

Check it with `deskcheck doctor` (`embedded-instance` and `embedded-seed` ok) and, after a run on this machine,
`gstat -h <full path of the instance>`: its next transaction is past the seed's when the application worked in
it (`gstat -h <alias>` resolves through gstat's own engine root, which may not be the application's).

Checked 2026-11-29 on a Delphi 2010 application with embedded Firebird 3. Measured on the developer's machine:
doctor all ok, the first case passed, and `gstat -h <alias>`, whose output named the instance file, showed a
next transaction past the seed's. Observed on a lane, with the same INI, `databases.conf` and seed pushed (and
start fixes that had nothing to do with the database): the application signed in to its database (its own
exception log names the database user), showed its main window, and the first case passed. `gstat -h` was not
run in the lane, so there the alias is inferred from that sign-in, not measured on the file; an application
that starts without its database shows nothing about the alias by starting.
