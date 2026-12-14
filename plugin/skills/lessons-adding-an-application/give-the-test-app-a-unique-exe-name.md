---
agent_step: adding-an-application
last_verified: 2026-10-24
---

# Give the test application an exe name nothing else on the lane uses

The runner closes the application by `[app] process` name and refuses to start while a process of that name is
still running. The wizard of an Inno Setup installer is `setup.exe` by default, and the guest also runs a `setup.exe` owned
by SYSTEM, most likely the Edge updater (the best-supported explanation, not a proven cause). The runner's close then failed with Access denied, or the pre-run check found a process that was
not the application. The Inno Setup wizard fixture is therefore built as `DeskcheckFixtureSetup.exe`
(`OutputBaseFilename`).

Before the first run, list the processes of the golden image and pick an exe name (and so a `process` value)
that none of them has: build the application with a distinctive output name instead of `setup`, `update`,
`install` or `launcher`.
