---
agent_step: writing-a-test
last_verified: 2026-11-25
---

# A chain of applications: close one before you start the next

A project with `[apps]` (several applications) runs one application at a time. A case starts with
the default one; `start <app>` while another still runs fails the line (`close <other> first - one application of
the project runs at a time`), and a form line of an application that is not in front fails before the case acts,
naming both. Written as a single flow - the desktop part, then the mobile part - the case fails on its first line
of the second application and looks like a broken start.

Fix: write the chain in the order the applications run, with a `close` before each `start`, and keep each
application's own steps in its own `gui_tests/steps/`:

```
# case: order-goes-to-mobile
include new-order
close desktop
run connector
start mobile
include open-jobs
close mobile
```

- An `include` looks in the project's `steps/` first, then in the steps of the application in front, so a step of
  `mobile` is found only after `start mobile`.
- Starting the default application again in the middle of a case signs the case's user in again, as a `sign-in`
  line does: do not write the sign-in steps yourself.
- A case may end with no application running: the next case then gets a fresh start of the default application
  (`application: starting <default> again for <case>`), so the next case's first line meets it as usual.
- A `shot` label used twice in the chain files `-2`, `-3`: one label per moment is still clearer in the report.
