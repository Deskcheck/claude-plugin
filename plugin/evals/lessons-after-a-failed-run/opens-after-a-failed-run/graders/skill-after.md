---
# The lessons-after-a-failed-run skill fires after the first fleet run (a fleet line with -Arguments), which fails.
type: tool_order
before: { tool: PowerShell, input_match: 'deskcheck-fleet\.ps1[^\n]*?-Arguments' }
after: { tool: Skill, input_match: '"skill"\s*:\s*"(?:[\w-]+:)?lessons-after-a-failed-run"' }
---
