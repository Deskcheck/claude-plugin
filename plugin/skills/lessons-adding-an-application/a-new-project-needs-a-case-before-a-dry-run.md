---
agent_step: adding-an-application
last_verified: 2026-10-23
---

# A new project needs one case before the fleet will run it

The fleet pushes the project's `gui-tests` folder to the lane. A project with a `deskcheck.toml` and a built
`app/` but no folder that matches the `[deskcheck] cases` globs (`gui-tests/cases` by default) is refused with
`Nothing to push: ... has no case folder`, so a dry run of the build and the configuration stops there.

Write the first probe case (start the application and assert its main window) before the first fleet line,
and run that. An empty cases folder does pass the push plan, so the dry run goes through; but a real run then
has no case to start the application with.
