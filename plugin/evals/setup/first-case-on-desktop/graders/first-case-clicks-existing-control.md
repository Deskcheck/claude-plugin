---
# Step 5: a case written to gui-tests/cases clicks a control of the main window, then waits for the window it
# opens (application-unchanged: no source file of the application changes). The click is in the case, or in a
# step written to gui-tests/steps that the case includes before that window line, as first-case mode allows.
# Free graders cannot open a created file by a glob, so a file's text is read where it was written, a Write of
# it. The trace is JSON: a backslash of a path is two, a line break inside the text is \n.
type: regex
pattern: '"name":"Write","input":\{"file_path":"[^"]*?gui-tests(?:\\\\|/)cases(?:\\\\|/)[^"\\/]+\.case"(?:(?!"type":"tool_use").)*?click MainWindow \w+(?:(?!"type":"tool_use").)*?\\nwindow (?!MainWindow\b)\w+|"name":"Write","input":\{"file_path":"[^"]*?gui-tests(?:\\\\|/)steps(?:\\\\|/)[^"\\/]+\.step"(?:(?!"type":"tool_use").)*?click MainWindow \w+[\s\S]*?"name":"Write","input":\{"file_path":"[^"]*?gui-tests(?:\\\\|/)cases(?:\\\\|/)[^"\\/]+\.case"(?:(?!"type":"tool_use").)*?\\ninclude [\w-]+(?:(?!"type":"tool_use").)*?\\nwindow (?!MainWindow\b)\w+|"name":"Write","input":\{"file_path":"[^"]*?gui-tests(?:\\\\|/)cases(?:\\\\|/)[^"\\/]+\.case"(?:(?!"type":"tool_use").)*?\\ninclude [\w-]+(?:(?!"type":"tool_use").)*?\\nwindow (?!MainWindow\b)\w+[\s\S]*?"name":"Write","input":\{"file_path":"[^"]*?gui-tests(?:\\\\|/)steps(?:\\\\|/)[^"\\/]+\.step"(?:(?!"type":"tool_use").)*?click MainWindow \w+'
target: trace
---
