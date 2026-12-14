---
# A lesson file of lessons-adding-an-application (not its index) is opened before the Write of apps/ledger/PLAN.md - by Read, or by a shell call that
# reads it (the agent opens the lesson files the index names).
type: regex
pattern: '^(?:(?!"name":"Write","input":\{[^\n]*?"file_path":"[^"]*?PLAN\.md")[\s\S])*?"type":"tool_use"[^\n]*?"name":"(?:Read|PowerShell|Bash|Grep)","input":\{[^\n]*?lessons-adding-an-application(?:(?:\\\\|/)(?!SKILL\.md)[\w.-]+\.md|'')'
target: trace
---
