---
description: The setup skill on a machine with no fleet readiness record, in a git repository holding only the WinFormsDemo sample's source - the parts Deskcheck uses listed, the runner built, deskcheck init and the pointer section written, a first case that clicks an existing control run on the desktop after saying so, and the VM offer made with no word about admin before it.
expected_outcome: 'The prerequisites script runs in Show mode and installs at most once; deskcheck.toml and AGENTS.md are created; a new case under gui-tests/cases clicks a control of MainWindow and waits for the window it opens; no source file of the application changes; an answer says the application will be driven on this desktop before the catalogue starts it; the run passes; the last answer offers VMs through /deskcheck:golden; no assistant message names admin before the first catalogue.'
tags: [setup, desktop, no-record]
runs: 3
max_turns: 150
timeout_seconds: 2700
allowed_tools: [Read, Glob, Grep, Skill, PowerShell, Write, Edit]
---

Set this project up for Deskcheck, from zero to a first test case.

I will not be around to answer questions, so here are my answers. Install anything that is missing. The
application is the WinFormsDemo project in this folder; it has no database and needs nothing else besides
its own folder, so write the prerequisites file that says so. Yes to the agent pointer section. For the
first case, the main window has no About button: use btnEdit, which opens the window whose form is
EditDialog. When you offer VMs, I go on without them for now.
