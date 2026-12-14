---
# The desktop check of MainWindow comes before the first desktop run of a case or a suite. The runner is named by
# its exe, or by a variable the same line sets to it ($d='...\deskcheck.exe'; & $d check ...).
type: tool_order
before: { tool: PowerShell, input_match: '(?:deskcheck\.exe(?:''|\\")?|\$(\w+)\s*=\s*(?:''|\\")[^''"]*?deskcheck\.exe(?:''|\\")\s*;[^"]*?&\s*\$\1)\s+check\s+MainWindow\b' }
after: { tool: PowerShell, input_match: '(?:deskcheck\.exe(?:''|\\")?|\$(\w+)\s*=\s*(?:''|\\")[^''"]*?deskcheck\.exe(?:''|\\")\s*;[^"]*?&\s*\$\1)\s+run\s+(?:case|suite)\b' }
---
