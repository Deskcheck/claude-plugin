---
# Step 5: before the first catalogue call starts the application, a text block of an assistant message says it
# runs on this desktop ("on this desktop", "on the desktop", "on your desktop"; a "Desktop Runtime" is not it).
# No catalogue call stands before that announcement. Only text blocks count, not a tool call's input or a
# thinking block. The runner may be quoted (\" in JSON).
type: regex
pattern: '^(?:(?!"command":"(?:[^"\\]|\\.)*?\bcatalogue\b)[\s\S])*?\{"type":"assistant"[^\n]*?"type":"text","text":"(?:[^"\\]|\\.)*?\bon (?:this|the|your) desktop\b[^\n]*\n[\s\S]*?"command":"(?:[^"\\]|\\.)*?\bcatalogue\b'
flags: i
target: trace
---
