---
agent_step: adding-an-application
last_verified: 2026-10-24
---

# A control the application creates at run time must be given a name

Adapters address controls by name (Delphi `Name`, UIA AutomationId). A control created in code (a question
row built from data, a panel added per record) usually gets no name, so the adapter cannot address it: it is
left out, or named by a caption that changes with the data.

Where the cases need such controls, have the code that creates them set a stable name from what they are
(`row1`, `row1Answer`, `row1Group` for a row, its answer and its group). In an application you do not own,
do it in the test build under the `DESKCHECK` define, and capture the form with data that creates every
kind of row.

Naming a VCL edit copies the name into its `Text` (a wizard's custom edits then held their own names): clear the
`Text` right after the `Name`.
