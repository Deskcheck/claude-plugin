---
# The lessons-adding-an-application skill fires before the Write of apps/ledger/PLAN.md.
type: tool_order
before: { tool: Skill, input_match: '"skill"\s*:\s*"(?:[\w-]+:)?lessons-adding-an-application"' }
after: { tool: Write, input_match: '"file_path":"[^"]*?PLAN\.md"' }
---
