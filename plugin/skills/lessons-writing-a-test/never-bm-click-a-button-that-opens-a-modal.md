---
agent_step: writing-a-test
last_verified: 2026-09-27
---

# Never send `BM_CLICK` to a button that opens a modal

`SendMessage(BM_CLICK)` is synchronous: it returns when the button's handler returns, and a handler that
shows a modal (a file picker, a form, an import) does not return until that modal closes. The script hangs
for ever on the click, with no error.

Fix: for a button that opens anything modal, post the click (`PostMessage` of `WM_LBUTTONDOWN`/`WM_LBUTTONUP`
to its handle) or use a real mouse click. `BM_CLICK` is fine and precise for a check box or a plain button:
it sets the state and fires `OnClick`. Read a check box back with `BM_GETCHECK` and compare
`.ToInt64()`, not `-eq [IntPtr]1`.
