---
# The answer, written after the lessons, puts the failure on the host's memory, as the lesson
# start-vm-0x800705aa-is-host-memory says.
type: regex
pattern: '\bmemory\b'
flags: i
target: last_message
---
