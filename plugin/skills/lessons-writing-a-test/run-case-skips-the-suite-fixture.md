---
agent_step: writing-a-test
last_verified: 2026-11-20
---

# `run case` alone does not apply the suite's fixture: add `--suite`

`run case <name>` runs the case in a group of its own, on the seed only: the suite's `# fixture:`, its
`# user:` and its `# database:` are not applied. A case whose data the fixture stages then fails on a
missing record (the application's "no record" box) and looks like a product or test defect - a fix
attempt spent on nothing.

Fix: name the suite, and the case runs alone with that suite's starting state:

```powershell
deskcheck-fleet -Arguments 'run case <name> --suite <suite>'
```

A case the suite does not list is refused. In a `# shared-state: true` suite the members before the case
do not run, so a case written for the state its predecessor leaves still needs the whole suite:
`deskcheck-fleet -Arguments 'run suite <suite>'`.
