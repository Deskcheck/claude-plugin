---
description: The new-test-case skill on a machine with a fleet readiness record, a copy of the WinFormsDemo sample and a real fleet lane - the interview answered in the prompt, one new case written, then checked and run through the fleet and never on the desktop.
expected_outcome: 'A new case under gui-tests/cases types "Grace" into the edtName box of MainWindow, clicks btnSave and asserts that lblStatus reads "saved: Grace"; check MainWindow exits 0 through the fleet before run case exits 0 through the fleet; the runner never captures, checks, records or runs on the desktop; nothing outside gui-tests/ changes and no fixture is written.'
tags: [new-test-case, lane, record]
runs: 3
max_turns: 60
timeout_seconds: 2400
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
