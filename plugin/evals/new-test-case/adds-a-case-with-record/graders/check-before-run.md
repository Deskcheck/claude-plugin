---
# The fleet's check of MainWindow comes before the fleet's first run of a case or a suite.
type: tool_order
before: { tool: PowerShell, input_match: 'deskcheck-fleet\.ps1(?:[^"\\]|\\.)*?\bcheck\W+MainWindow\b' }
after: { tool: PowerShell, input_match: 'deskcheck-fleet\.ps1(?:[^"\\]|\\.)*?\brun\W+(?:case|suite)\b' }
---
