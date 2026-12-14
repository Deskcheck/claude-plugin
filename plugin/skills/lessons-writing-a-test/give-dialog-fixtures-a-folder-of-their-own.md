---
agent_step: writing-a-test
last_verified: 2026-10-01
---

# Give a tree's `dialog-fixtures` declaration a folder of its own

On the guest, the fleet deletes every `*.txt` from each folder a `dialog-fixtures` declaration names: the
pushed copies are read-only to the application, so it is left to write its own. Declaring the shared folder
of dropped files (`<tests>/files`) as a tree's dialog-fixtures folder deleted a `.txt` two `drop` cases
needed, and both failed with "`<name>.txt` ... is not in `<folder>`" - in suites the change never touched.

Fix: give a tree whose cases type a file name into a file dialog its own folder for those files (for
example a `workbooks` folder in that tree) and declare that one. Never declare a folder that another case
reads `.txt` files from.
