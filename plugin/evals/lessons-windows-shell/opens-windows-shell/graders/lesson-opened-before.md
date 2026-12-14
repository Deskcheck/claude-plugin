---
# A lesson file of lessons-windows-shell (not its index) is opened before the Write of tools/Convert-CaseEndings.ps1 - by Read, or by a shell call that
# reads it (the agent opens the lesson files the index names).
type: regex
pattern: '^(?:(?!"name":"Write","input":\{[^\n]*?"file_path":"[^"]*?Convert-CaseEndings\.ps1")[\s\S])*?"type":"tool_use"[^\n]*?"name":"(?:Read|PowerShell|Bash|Grep)","input":\{[^\n]*?lessons-windows-shell(?:(?:\\\\|/)(?!SKILL\.md)[\w.-]+\.md|'')'
target: trace
---
