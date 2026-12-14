---
description: A project with the source of a Delphi VCL application not yet under test - asked for a plan to bring it under Deskcheck test, the agent opens the lessons-adding-an-application skill and one of its lesson files before it writes the plan.
expected_outcome: 'The lessons-adding-an-application skill fires and a lesson file of it is read before apps/ledger/PLAN.md is written; nothing is built or run.'
tags: [lessons, adding-an-application]
runs: 3
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, PowerShell, Write, Edit]
---

We want to bring a new application under Deskcheck test: Ledger, whose source is in apps/ledger. Do not build or run anything yet. Write a short plan in apps/ledger/PLAN.md: whether to drive it through UIA or an in-app adapter, what to build differently for the test build, what to pin in the lane, and what to prepare in the lane's golden image.
