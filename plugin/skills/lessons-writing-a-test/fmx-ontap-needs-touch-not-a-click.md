---
agent_step: writing-a-test
last_verified: 2026-11-01
---

# An FMX `OnTap` needs a touch: a `click` never fires it

On Windows, FMX reaches `OnTap`, a long tap and a double tap (`OnGesture`) only from touch input. A mouse
click fires `OnClick` and nothing else, so a `click` on a control that has only an `OnTap` handler passes as
an action and changes nothing: the assertion after it fails as if the handler were broken.

Use the touch verbs, `tap`, `longpress` and `doubletap` (`docs/format-v1.md` of the Deskcheck source), for a
control with an `OnTap` or a gesture handler. Measured on a fleet lane with no touch hardware: an injected tap fired `OnTap` then
`OnClick`; a press held 1.5 s fired a long tap after about 0.5 s, a second long tap, and an `OnTap` on
release; two taps 120 ms apart fired `OnTap` and `OnClick`, then a double tap and another `OnTap`.

- **Assert the effect, never a count of events.** FMX sends extra `OnTap` and long-tap events around a
  gesture.
- **Start the application from the run.** FMX registers a form for touch only when a touch digitizer is ready
  as the form is created. A run with a touch action creates the device before it starts the application; an
  application that was already running before that (a case that attaches to it) never takes touch, and every
  tap is lost without an error.
- Touch verbs take `once` and `@ dx,dy`, not `obscured`, `interfered` or `hold`.
