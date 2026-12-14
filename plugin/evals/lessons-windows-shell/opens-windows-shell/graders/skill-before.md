---
# The lessons-windows-shell skill fires before the Write of tools/Convert-CaseEndings.ps1.
type: tool_order
before: { tool: Skill, input_match: '"skill"\s*:\s*"(?:[\w-]+:)?lessons-windows-shell"' }
after: { tool: Write, input_match: '"file_path":"[^"]*?Convert-CaseEndings\.ps1"' }
---
