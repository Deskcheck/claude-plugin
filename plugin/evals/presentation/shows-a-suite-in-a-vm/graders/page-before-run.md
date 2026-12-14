---
# The page is written before the suite runs: a Write of an HTML file of .deskcheck/presentation comes before
# the -Vm run.
type: tool_order
before: { tool: Write, input_match: '"file_path":"[^"]*?presentation(?:\\\\|/)[^"\\/]+\.html"' }
after: { tool: PowerShell, input_match: '(?:deskcheck|run)-fleet\.ps1(?=(?:[^"\\]|\\.)*?-[Vv][Mm]\b)(?=(?:[^"\\]|\\.)*?\brun\W+suite\W+demo\b)' }
---
