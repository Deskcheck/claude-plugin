---
agent_step: writing-a-test
last_verified: 2026-09-07
---

# Decide a control's window class before you read its text: `WM_GETTEXT` can crash the application

`WM_GETTEXT` is not a passive read. Sent to a third-party rich-text control (`TRichViewEdit`), it raised an
access violation inside the application every time, while the same application left alone, switched
between tabs and photographed never faulted. A probe that dumps every child control's text then crashes the
application once per cycle, and the crash reads as a product defect: it cost a day. Two places sent the
message, and fixing the obvious one was not enough: the control dump, and a lookup that found a button by
comparing every child's text with a caption.

Fix: call `GetClassName` first and read text only from classes you know are safe (`Button`, `Edit`,
`Static`, `TButton`, `TEdit`); never read a third-party control's text you do not need.
