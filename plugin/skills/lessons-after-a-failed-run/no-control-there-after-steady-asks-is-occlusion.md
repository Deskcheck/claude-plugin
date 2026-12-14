---
agent_step: after-a-failed-run
last_verified: 2026-10-23
---

# `found NoControlThere` after many steady asks means something covers the application

Before it acts, the runner asks the application which control is at the target point. A failure such as
`expected MainForm.Button1, found NoControlThere (locator.no_window_at_point) after 3.1s and 13 asks` means
the point answered "not one of mine" every time: another process's window sits over it (a console window, a
toast, a system dialog in the guest). The runner has already brought the form to the front once, so the
cover came back. That is the correct answer, not a locator miss. `(locator.no_control_at_point)` is another
failure: the application answered, and the control under the point has no name - fix the catalogue or the
case, not the machine. Two tells of a cover, readable without a re-run:
many consistent asks in a short wait (a real timing miss varies, and catalogue drift finds the *wrong*
control, not *no* control), and a target on a window the case barely changes, such as the main window.

Fix: open the failure picture and name the window in front. Do not change the locator, the catalogue or
the case for it. Re-run the suite alone; a cover that comes back is the environment, to be fixed in the
golden image or recorded as a sighting, not in the test.
