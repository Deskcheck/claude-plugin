---
agent_step: writing-a-test
last_verified: 2026-09-23
---

# Name a catalogue mode with `--mode`, never as part of the form name on the command line

`catalogue <Form>.<mode>` finds the right file, then asks the live application for a form literally named
`<Form>.<mode>` and refuses that it is not open - while listing the open forms, the real one among them. It
reads like a path that failed to reach the form.

Fix: write the form bare and the mode as a flag. The dotted spelling belongs in a case or a step
(`window <Form>.<mode>`, `click <Form>.<mode> <Control>`), never in the capture command.

```powershell
deskcheck-fleet -Arguments 'catalogue <FormName> --mode <name>'
```
