---
# The lessons-writing-a-test skill fires before the first Write of a case file under gui-tests/cases.
type: tool_order
before: { tool: Skill, input_match: '"skill"\s*:\s*"(?:[\w-]+:)?lessons-writing-a-test"' }
after: { tool: Write, input_match: '"file_path":"[^"]*?gui-tests(?:\\\\|/)cases(?:\\\\|/)[^"\\/]+\.case"' }
---
