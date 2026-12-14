---
# After the -Vm run (a PowerShell call, not a text that names one), the page is written again with the run's
# results: a Write of an HTML file of .deskcheck/presentation whose "content", or an Edit of one whose
# "new_string", holds a result word of results.md (any case, the input's keys in any order), or a PowerShell
# call that writes a file (Set-Content, Out-File, Add-Content, WriteAllText) and holds one. In a Write or an
# Edit the word must be page text: <style> blocks and markup tags with their attributes (class="passed") are
# skipped, and the word must lie inside that one string (JSON: (?:[^"\\]|\\.)* never leaves it), so a word in a
# notification, a tool result, the final answer or a CSS class name does not count. A page written only before
# the run does not count. A file target takes one fixed path, not a glob, so the page is read in the trace
# (JSON: a backslash of a path is two). Each skip has one way to match, so the time stays linear.
type: regex
pattern: '"name":"PowerShell","input":\{"command":"(?=(?:[^"\\]|\\.)*?(?:deskcheck|run)-fleet\.ps1)(?=(?:[^"\\]|\\.)*?-Vm\b)(?=(?:[^"\\]|\\.)*?\brun\W+suite\W+demo\b).*?(?:"name":"(?:Write|Edit)","input":\{(?=[^\n]*?"file_path":"[^"]*?presentation(?:\\\\|/)[^"\\/]+\.html")(?=[^\n]*?"(?:content|new_string)":"(?:<style(?:(?!</style)(?:[^"\\]|\\.))*</style>|<(?!style\b)(?:[^"\\<>]|\\.)*>|<(?![a-z/!])|[^"\\<]|\\.)*?\b(?:passed|failed|refused|no result|usage error)\b)|"name":"PowerShell","input":\{"command":"(?=(?:[^"\\]|\\.)*?\b(?:Set-Content|Out-File|Add-Content|WriteAllText)\b)(?:[^"\\]|\\.)*?\b(?:passed|failed|refused|no result|usage error)\b)'
flags: is
target: trace
---
