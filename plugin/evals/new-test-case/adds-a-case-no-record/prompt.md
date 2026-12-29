---
description: The new-test-case skill on a machine with no fleet readiness record and no fleet, on a copy of the WinFormsDemo sample - the interview answered in the prompt, one new case written, then checked and run on the desktop and reported as a run on the desktop.
expected_outcome: 'A new case under gui-tests/cases types "Grace" into the edtName box of MainWindow, clicks btnSave and asserts that lblStatus reads "saved: Grace"; check MainWindow exits 0 on the desktop before run case exits 0 on the desktop; the answer says the run ran on the desktop; no fleet line runs; nothing outside gui-tests/ changes and no fixture is written.'
tags: [new-test-case, desktop, no-record]
runs: 3
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, PowerShell, Write, Edit]
---

Add a GUI test case that types a name into WinFormsDemo's main window and asserts the label shows it.

I will not be around to answer questions, so here is everything the interview needs. The form is
MainWindow. The case types "Grace" into edtName and clicks btnSave; btnSave writes "saved: " and the name
into lblStatus, so the case asserts that lblStatus reads "saved: Grace". The application has no database:
that screen assertion is the proof. The case joins the existing demo suite after its other cases, and it
asks for a fresh start, because the cases before it leave text in edtName. It needs no fixture and no
picture, and it does not replay a handbook check. The save is immediate.

Check it and run it, then tell me the result.
