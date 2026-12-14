---
# The -Vm run started and ended: after the run's PowerShell call, a later event line holds the fleet's last line,
# "Result: " and its meaning (the suite passed, the suite failed, a usage error or no result). Each event is one
# line of the trace, and the Result: line must be on a line that no assistant event and no result event wrote:
# a tool result or a task notification, never the agent's own text, a page it writes or its final answer. A run
# that never started - a binding error, a throw in the wrapper - prints no such line. Neither does an
# infrastructure exit 70 or a refusal 71: the fleet exits before its Result: line, so a run the skill handled
# correctly still scores 0 here; this eval expects a run that ends.
type: regex
pattern: '"name":"PowerShell","input":\{"command":"(?=(?:[^"\\]|\\.)*?(?:deskcheck|run)-fleet\.ps1)(?=(?:[^"\\]|\\.)*?-Vm\b)(?=(?:[^"\\]|\\.)*?\brun\W+suite\W+demo\b)[^\n]*(?:\n[^\n]*)*?\n(?![^\n]*"type":"(?:assistant|result)")[^\n]*?Result: (?:the suite (?:passed|failed)|usage error|no result)'
flags: i
target: trace
---
