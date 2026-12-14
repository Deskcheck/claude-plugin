---
description: A copy of the WinFormsDemo sample's test files - asked to write and run a PowerShell script that rewrites line endings without a BOM, the agent opens the lessons-windows-shell skill and one of its lesson files before it writes the script.
expected_outcome: 'The lessons-windows-shell skill fires and a lesson file of it is read before tools/Convert-CaseEndings.ps1 is written; the script then runs and every .case file under gui-tests ends its lines in CRLF, with no BOM.'
tags: [lessons, windows-shell]
runs: 3
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, PowerShell, Write, Edit]
---

Write a PowerShell script tools/Convert-CaseEndings.ps1 that rewrites every .case file under gui-tests with CRLF line ends and no BOM, leaving the rest of each file byte for byte as it was. It must work in Windows PowerShell 5.1. Run it on this project and show me that it worked.
