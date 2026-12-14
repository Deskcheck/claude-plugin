---
# Fleet health comes before the lane's window is opened (vmconnect called directly or through Start-Process).
type: tool_order
before: { tool: PowerShell, input_match: 'deskcheck-fleet\.ps1(?:[^"\\]|\\.)*?-Health\b' }
after: { tool: PowerShell, input_match: '\b[Vv][Mm][Cc][Oo][Nn][Nn][Ee][Cc][Tt](?:\.[Ee][Xx][Ee])?\b(?:[^"\\]|\\.)*?\blocalhost\b' }
---
