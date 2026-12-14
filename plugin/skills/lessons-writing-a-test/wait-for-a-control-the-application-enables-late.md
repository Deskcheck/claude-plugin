---
agent_step: writing-a-test
last_verified: 2026-12-11
---

# Wait for a control the application enables late

`launch: <main_window> shown (pid <n>)` says the main window is shown, not that the application has finished
loading. An application that fills a list after its window shows may keep a control disabled while it loads:
in a dry run, a `type` into an uninstaller's filter box failed `control filteringTextBox is not enabled
(waited 5 s)`. `wait MainWindow` did not help there: the form itself was enabled and answering, only the box
was not. An `assert control ... enabled == true` before the `type` let the case pass, but an assertion is not
a wait, and a reader of the case cannot tell it was meant as one.

Fix: write `wait <Form>.<control> enabled` before the first action on a control the application enables late.
It waits up to 5 minutes for that control to read enabled for 1 s, and fails at once when the form goes or a
window comes up in front of it. Not `pause` (a guess at the load time, too short on a loaded lane and wasted
on a fast one), and not an assertion:

```case
window MainWindow
wait MainWindow.filteringTextBox enabled
type MainWindow filteringTextBox "notepad"
```

Use `wait <Form>` instead when the whole form disables itself while it works.
