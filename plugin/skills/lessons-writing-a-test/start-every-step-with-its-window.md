---
agent_step: writing-a-test
last_verified: 2026-09-24
---

# Start every step with a `window` line for the form it acts on

A step is spliced in exactly as written, into a case or into a catalogue's `# path:`. Where a step's first
action fires at a form the previous step has merely asked for, it races the form's opening: one such path
lost once and won twice unchanged, and the failure pictures showed the window present and still painting.
Worse, when a catalogue's path waited at a seam and the case built from the same steps did not, the
catalogue described a screen the case never drove: the capture was clean and the case was red.

Fix: open each step with `window <Form>` for the form it acts on, as the samples' steps do, so every seam
waits, whichever file includes the step:

```step
# step: open-edit-dialog
window MainWindow
click MainWindow btnEdit
```
