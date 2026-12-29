---
agent_step: after-a-failed-run
last_verified: 2026-12-02
---

# "window '<Form>' did not appear" (or "could not be found for sure"): read whether the application was still answering

Two opposite causes give the same `window '<Form>' did not appear within <n>s`: the action before it was
swallowed (a modal arrived between the runner's check and the injected click, or the click landed on
something inert) and the application sits idle; or the action landed and the application hung while
opening the form. They need opposite fixes. The runner asks the application once when the wait runs out
and adds the answer: `the application was still answering /locate, so its main thread was idle and the
form was simply never asked for`, or `... had stopped answering /locate (app hung or gone) ...`, or `the application
answered /locate, but its window took no message, so its main thread was busy with, or hung by, the work before this line`.
With the `win32`, `wpf`, `winforms` and `uia` adapters `idle` can be wrong: a main thread that waits for other work, in a
`Task.Wait` say, still answers.

Measured: a case failed about 2 runs in 23. The application was still answering, and the report's
interruption record showed a sign-in dialog that arrived after the click and was dismissed before the
wait - the click had been eaten by that dialog. The same click path passed four more times in that run, and
an immediate re-run passed in full.

Fix: "still answering" means look for what took the action (a dismissal recorded before the wait, a window
in the failure picture), not at the form or its locator. "Stopped answering" and "took no message" mean look at what the action
started. Either way, a single occurrence is a re-run and a report, not an edit to the case.

Two more texts name the window state instead (`<Form>` may be followed by a `[windows]` alias detail,
and the application's top-level windows follow the text): `window '<Form>' could not be found for sure within
<n>s — ..., and a window of the application did not say which window it is; the form may be on screen` (a
binding whose matcher got no answer from a window, e.g. a busy UI thread), and `window '<Form>' did not appear
as one window within <n>s — ..., and more than one window of the form is on screen`. The first says the form
may be there, not that it is: it may also be absent, so a swallowed action is still possible - read the failure
picture, then look at what kept the application's windows from answering. The second is never a swallowed
action: look at which step left a second window of the form open.

A form the wait saw on screen is named from the wait's last poll; a form it did not find is looked
for once more when the failure is built (absent, or one of the two texts above). A form on screen at the last
poll but not held still fails `window '<Form>' was on screen but did not hold still within <n>s — the
application was still answering /locate, so its main thread was idle while the form was on screen`; the
sign-in step's main window, on screen but not held enabled for the hold, fails `window '<Form>' was not shown
enabled for <h>s within <n>s` with the same clause. A whole-form `look` fails `form '<Form>' was on screen but
did not hold still`. None of these is a swallowed action: the form came. It may have been moving (an
animation, a layout that keeps resizing it) or only just appeared at the last poll; under the hold, look at
the window that kept it disabled. When /locate had stopped answering, the window state follows the main
thread's: `... had stopped answering /locate (app hung or gone), so its main thread was still busy with, or
hung by, the action before this wait; more than one window of the form is on screen` (or `; a window of the
application did not say which window it is; the form may be on screen`). When the runner could read the
process and the machine, `(when the ask ran out: ...)` stands before the `;`: read it as
[adapter silence](adapter-silence-is-a-busy-ui-thread.md) says. Chase the hang first; the window
state says where it left the application.
