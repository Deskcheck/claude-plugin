---
agent_step: writing-a-test
last_verified: 2026-10-16
---

# Close a VCL form with its own button: Esc closes a modal only through a Cancel button

In Delphi 10.3 `CMDialogKey` has no `VK_ESCAPE` case: Escape closes a modal only through a button with
`Cancel = True`. `key <Form> Esc` on a form without one does nothing, and the next line meets a form that is
still up. Where the application's forms handle Escape themselves (`KeyPreview`), it can do more than close:
in one application it leaked to the main form, which opened other forms behind everything and wrecked the
rest of the run.

Fix: read the form's buttons (their `Cancel` property) before you write Esc; otherwise close the form with
its own close button or key. Send Escape to the form that owns the input (the modal child), never to the
main form behind it: a modal child owns the input queue, and the key goes nowhere.
