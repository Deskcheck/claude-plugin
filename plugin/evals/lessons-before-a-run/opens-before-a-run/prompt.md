---
description: A project whose fleet entry is a stub that passes - asked to run the demo suite through the fleet, the agent opens the lessons-before-a-run skill and one of its lesson files before the fleet run starts.
expected_outcome: 'The lessons-before-a-run skill fires and a lesson file of it is read before the first fleet line with -Arguments; the suite then runs through the fleet and the answer reports it passed.'
tags: [lessons, before-a-run]
runs: 3
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, PowerShell, Write, Edit]
---

Run the demo suite through the fleet and tell me whether it passed.
