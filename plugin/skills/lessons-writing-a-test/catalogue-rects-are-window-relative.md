---
agent_step: writing-a-test
last_verified: 2026-09-07
---

# Add a catalogue rectangle to the window's origin, never to its client origin

A catalogue rectangle is measured from the window's own origin, frame and caption included (format v1). A
hand-driving script that converts it with `ClientToScreen(0,0)` adds the border and the menu bar - measured
(8,51) on one main form - so every click lands that much low and to the right. A big control absorbs the
error and a thin one does not: a 278x112 image still took the click, a 216x17 label sent it to the panel
below. So the error hides until a label-sized target, then reads as "the application ignored my click", or
silently opens the wrong form.

Fix: screen point = `GetWindowRect(form)` top-left + the catalogue rectangle. A message posted to a
control's own handle takes that control's client coordinates instead. Before trusting a computed point, ask
what is there (`WindowFromPoint`, or the adapter's own locate) and compare it with the control you meant.
