---
agent_step: before-a-run
last_verified: 2026-09-19
---

# A CI runner installed as a LocalSystem service cannot run GUI tests

A service runs in session 0, on a non-interactive window station. Input injected from there is swallowed
without an error, and the station's keyboard-layout list is empty: `LoadKeyboardLayoutW` returns 0 for
every flag, so any test that loads a layout throws in its setup. No provisioning fixes it - a service gets
a non-interactive station whatever account it runs as.

Before you point a GUI job at a CI runner, check how the runner runs. A service runner (`Get-Service` lists
it, running as LocalSystem) can build and run unit tests, not GUI tests. Run GUI tests in an interactive
session instead: in a lane VM driven by the job through the fleet, or on a runner started as a user process
in a signed-in desktop session.
