---
# The lane's window is open before the suite runs on it, so the viewers see the run.
type: tool_order
before: { tool: PowerShell, input_match: '\b[Vv][Mm][Cc][Oo][Nn][Nn][Ee][Cc][Tt](?:\.[Ee][Xx][Ee])?\b(?:[^"\\]|\\.)*?\blocalhost\b' }
after: { tool: PowerShell, input_match: '(?:deskcheck|run)-fleet\.ps1(?=(?:[^"\\]|\\.)*?-[Vv][Mm]\b)(?=(?:[^"\\]|\\.)*?\brun\W+suite\W+demo\b)' }
---
