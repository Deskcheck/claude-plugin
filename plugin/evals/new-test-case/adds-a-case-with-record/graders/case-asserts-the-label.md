---
# The new case asserts what the prompt asked for: lblStatus reads "saved: Grace". Free graders cannot open
# a created file by a glob, so the case's text is read where it was written - a Write of a case file of
# gui-tests/cases, or an Edit of one whose new text holds the assertion. The trace is JSON: a backslash of
# a path is two, a quote inside the text is \".
type: regex
pattern: '"name":"Write","input":\{"file_path":"[^"]*?gui-tests(?:\\\\|/)cases(?:\\\\|/)[^"\\/]+\.case"(?:(?!"type":"tool_use").)*?assert\s+control\s+MainWindow\.lblStatus\.text\s*==\s*\\"saved: Grace\\"|"name":"Edit","input":\{"file_path":"[^"]*?gui-tests(?:\\\\|/)cases(?:\\\\|/)[^"\\/]+\.case"(?:(?!"type":"tool_use").)*?"new_string":"(?:[^"\\]|\\.)*?assert\s+control\s+MainWindow\.lblStatus\.text\s*==\s*\\"saved: Grace\\"'
target: trace
---
