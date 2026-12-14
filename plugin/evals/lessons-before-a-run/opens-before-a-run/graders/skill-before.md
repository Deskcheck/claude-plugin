---
# The lessons-before-a-run skill fires before the first fleet run (a fleet line with -Arguments).
type: tool_order
before: { tool: Skill, input_match: '"skill"\s*:\s*"(?:[\w-]+:)?lessons-before-a-run"' }
after: { tool: PowerShell, input_match: 'deskcheck-fleet\.ps1[^\n]*?-Arguments' }
---
