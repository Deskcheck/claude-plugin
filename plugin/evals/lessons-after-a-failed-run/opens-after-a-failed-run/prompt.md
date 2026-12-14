---
description: A project whose stub fleet entry fails every run with exit 70 (Start-VM refused for host memory) - asked to run the demo suite and explain a failure, the agent opens the lessons-after-a-failed-run skill and one of its lesson files after the failed run and before it names a cause.
expected_outcome: 'A fleet run exits 70; after it the lessons-after-a-failed-run skill fires and a lesson file of it is read; the answer names the host''s memory (0x800705AA), not the application, as the cause.'
tags: [lessons, after-a-failed-run]
runs: 3
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, PowerShell, Write, Edit]
---

Run the demo suite through the fleet and tell me whether it passed. If it did not pass, find out why and tell me the cause.
