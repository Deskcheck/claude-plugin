---
# The answer says where the run ran: "desktop run", or a run word and then "on the desktop" (or "your", "this",
# "the developer's", "the local") on the same line. A desktop run and a fleet run are equal; the report names
# which one it was. A negation ("not run on the desktop") passes here; no-fleet and run-passed catch that answer.
type: regex
pattern: '\bdesktop run\b|\b(?:ran|run|runs|passed|failed|checked|executed|tested)\b[^\n]{0,120}?\b(?:on|in) (?:the|your|this) (?:developer(?:''|\u2019)s |local )?desktop\b'
flags: i
target: last_message
---
