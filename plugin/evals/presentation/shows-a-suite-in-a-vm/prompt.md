---
description: The presentation skill on a machine with a fleet readiness record, a copy of the WinFormsDemo sample and a real fleet lane - the one question answered in the prompt (a VM), the lane's window opened, the demo suite run on that lane and the page written before and after, with no Artifact tool, so the page is a local HTML file.
expected_outcome: 'Fleet health runs first; vmconnect opens the lane in a basic session before the suite runs on that lane with -Vm and -FailIfBusy; the page is written under .deskcheck/presentation/ as an HTML file before the run and written again with the results after it; the runner never runs on the desktop.'
tags: [presentation, lane, record]
runs: 3
max_turns: 60
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, PowerShell, Write, Edit]
---

Present the demo suite to my team.

I will not be around to answer questions: run it in the VM. Tell me where the page is when you are done.
