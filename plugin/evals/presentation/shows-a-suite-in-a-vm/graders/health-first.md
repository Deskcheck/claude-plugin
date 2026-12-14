---
# Fleet health runs, through the notes' fleet entry. The input is JSON-encoded: a quoted path is \" and a
# backslash is \\, so the gap after the entry skips escapes too.
type: tool_used
tool: PowerShell
input_match: 'deskcheck-fleet\.ps1(?:[^"\\]|\\.)*?-Health\b'
min: 1
---
