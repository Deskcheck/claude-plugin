---
# A lesson file of lessons-before-a-run (not its index) is opened before the first fleet run (a fleet line with -Arguments) - by Read, or by a shell call that
# reads it (the agent opens the lesson files the index names).
type: regex
pattern: '^(?:(?!"name":"PowerShell","input":\{[^\n]*?deskcheck-fleet\.ps1[^\n]*?-Arguments)[\s\S])*?"type":"tool_use"[^\n]*?"name":"(?:Read|PowerShell|Bash|Grep)","input":\{[^\n]*?lessons-before-a-run(?:(?:\\\\|/)(?!SKILL\.md)[\w.-]+\.md|'')'
target: trace
---
