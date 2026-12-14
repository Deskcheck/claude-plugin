---
agent_step: adding-an-application
last_verified: 2026-11-11
---

# An application that upgrades its own database gets a seed catalogue, with backups taken on the lanes

A lane holds one seed, baked into `golden-idle`. An application that upgrades its schema each release (one
data-model version, a constant in its source) then upgrades the seed in every sign-in (one gate went from 35
to 59 minutes) or refuses it; reseeding a lane for one branch breaks every other branch on it.

Give such a project `[seed_catalogue]` in `deskcheck.toml` (one `seed-<n>.bak` per version, a `build`
script under the pushed `gui-tests` that updates the restored database to version n), and have its wrapper
pass `-SeedVersion <n>` to the gate. The run brings its own seed; a missing version is built in that run.

The build script must leave the application closed when it exits: the gate then backs the database up with
`deskcheck prepare --backup-to`, which refuses while the application runs, so the build ends with no result
(70). An application that upgrades its database at sign-in has to be started, signed in, closed and waited
for (its process gone, child processes too) inside the script.

Take every backup on the lanes' SQL Server, never on the developer's: a backup restores only on its own
version or a newer one. A host's SQL Server 2019 backup was converted on a lane's restore (database version
904 to 998, SQL Server 2025), and a backup that lane takes will not restore on an older server. Make the first
backup on a server no newer than any lane's and let a lane build the rest.

The catalogue serves the `[database]` block only. A database lane whose machine file holds only
`[databases.<engine>]` blocks refuses such a project in the guest preflight ("names no [database]
instance, [database] user, [database] seed_path"); run it on lanes whose machine file has a `[database]`.
