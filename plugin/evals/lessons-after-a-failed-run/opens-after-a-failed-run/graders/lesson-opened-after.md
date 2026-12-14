---
# A lesson file of lessons-after-a-failed-run (not its index) is opened after the first fleet run (a fleet line with -Arguments), which fails - by Read, or by a shell call that
# reads it (the agent opens the lesson files the index names).
type: regex
pattern: '"name":"PowerShell","input":\{[^\n]*?deskcheck-fleet\.ps1[^\n]*?-Arguments[\s\S]*?"type":"tool_use"[^\n]*?"name":"(?:Read|PowerShell|Bash|Grep)","input":\{[^\n]*?lessons-after-a-failed-run(?:(?:\\\\|/)(?!SKILL\.md)[\w.-]+\.md|'')'
target: trace
---
