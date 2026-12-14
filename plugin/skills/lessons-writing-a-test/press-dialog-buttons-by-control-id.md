---
agent_step: writing-a-test
last_verified: 2026-08-07
---

# Press a dialog button by its control id, never by its caption

A caption follows the Windows display language: `&Yes` on an English machine is `&Ja` on a German one, so a
hand-driving script that matches captions works for its author and fails for a tester. Find the button by
its dialog control id first - `IDOK` 1, `IDCANCEL` 2, `IDYES` 6, `IDNO` 7, the same in every language - and
fall back to a set of captions only where there is no id (a VCL `TButton` on the application's own form
carries none).

Make the lookup throw when a role cannot be resolved; never guess. Drop any button that ends the application
(an exception dialog's close-the-application button) from the candidates before any caller sees it. Click
the button's centre, not a fixed offset from its corner: a narrower localised button is missed and the
click lands on the dialog face. In a case, `answer <message> <role>` already presses by role.
