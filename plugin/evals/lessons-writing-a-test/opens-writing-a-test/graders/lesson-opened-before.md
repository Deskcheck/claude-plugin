---
# A lesson file of lessons-writing-a-test (not its index) is opened before the first Write of a case file under gui-tests/cases - by Read, or by a shell call that
# reads it (the agent opens the lesson files the index names).
type: regex
pattern: '^(?:(?!"name":"Write","input":\{[^\n]*?"file_path":"[^"]*?gui-tests(?:\\\\|/)cases(?:\\\\|/)[^"\\/]+\.case")[\s\S])*?"type":"tool_use"[^\n]*?"name":"(?:Read|PowerShell|Bash|Grep)","input":\{[^\n]*?lessons-writing-a-test(?:(?:\\\\|/)(?!SKILL\.md)[\w.-]+\.md|'')'
target: trace
---
