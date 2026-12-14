---
agent_step: adding-an-application
last_verified: 2026-10-14
---

# A WinForms tool strip's buttons have no id under UIA, only their captions

Under UIA a WinForms `ToolStrip` button carries no AutomationId, only its localized caption; an all-digit
AutomationId is treated as absent; and nested panels can share one name (a `pMain` inside a user control
inside another `pMain`). Such a control is named by its quoted caption or by the shortest ancestor path that
is unique (`ucTaskThumbnailView/pMain`), and a capture that cannot set two controls apart leaves them out.

So a WinForms application under UIA depends on its UI language: pin it in the seeded settings before the
first capture, and read every caption name and path name in the catalogue as a measured fact, not as a name
you can guess from the source code.
