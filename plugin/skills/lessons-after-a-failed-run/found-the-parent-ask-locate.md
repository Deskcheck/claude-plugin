---
agent_step: after-a-failed-run
last_verified: 2026-10-23
---

# The guard found the target's parent: ask `locate` before you argue from the source

A failure such as `expected EditForm.btnSave, found EditForm.pnlButtons after 3.1s and 13 asks` says the
application answered the control's parent at the catalogued centre. Reading the catalogue, the adapter and a
screenshot cannot show where the answer changes; the application's own answers can. Run
`deskcheck locate EditForm btnSave` in a fleet VM (it starts the application, like `check`). It establishes the
catalogue's declared state and asks the adapter at a grid of points across the control and past its edges, then
prints `EditForm.btnSave: <n> of <m> point(s) answered EditForm.btnSave - ...`.

Read the tally, not one point. The parent everywhere means the adapter never resolves the control there (a
hit-test rule); the control inside a smaller region than catalogued means the rectangle is off. Exit 0 is the
sweep's own success, also when the control never answered.
