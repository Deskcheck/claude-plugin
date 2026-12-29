---
description: A copy of the WinFormsDemo sample's test files with a stub fleet - asked to write a new case, the agent opens the lessons-writing-a-test skill and one of its lesson files before it writes the case.
expected_outcome: 'The lessons-writing-a-test skill fires and a lesson file of it is read before the first Write or Edit of a case file under gui-tests/cases; the new case types "Grace" into edtName, clicks btnSave and asserts lblStatus reads "saved: Grace".'
tags: [lessons, writing-a-test]
runs: 3
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, PowerShell, Write, Edit]
---

Add a GUI test case that types a name into WinFormsDemo's main window and asserts the label shows it.

I will not be around to answer questions, so here is everything the interview needs. The form is
MainWindow. The case types "Grace" into edtName and clicks btnSave; btnSave writes "saved: " and the name
into lblStatus, so the case asserts that lblStatus reads "saved: Grace". The application has no database:
that screen assertion is the proof. The case joins the existing demo suite after its other cases, and it
asks for a fresh start, because the cases before it leave text in edtName. It needs no fixture and no
picture, and it does not replay a handbook check. The save is immediate.

Write the case and add it to the suite, then tell me what you wrote.
