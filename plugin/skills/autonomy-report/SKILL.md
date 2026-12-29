---
name: autonomy-report
description: Use when the developer asks how autonomous the Agent was on a branch - "autonomy report", "how autonomous was this", "telemetry report", "what is behind <field>", /deskcheck:autonomy-report. Computes every field from the branch's telemetry Journal and the gate's run log, never from memory.
---

# Autonomy report

The report is computed by the plugin's `journal/report.py` from the branch's Journal
(`<dir>/<branch>.jsonl`, `[journal] dir` of the project's `deskcheck.toml`), up to its last Event. It
reads the file and never writes it. The gate's verdict comes from the run log that `[journal] gate_log`
names, when the project has one. The project's notes file (`[agent] notes` in `deskcheck.toml`) may say
when the report is used and name the page that explains its fields: read it first.

1. Run the report for the current branch, or for another branch whose Journal is in this tree:

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/journal/report.py"
   python "${CLAUDE_PLUGIN_ROOT}/journal/report.py" --branch x-0-no-such-branch  # exit 3: no Journal
   ```

   Run it in the checkout the branch is checked out in, on the machine that records its Journal, before the
   landing. Anywhere else the Journal is a copy: the implementation and the verification are never YES
   there. In a project with a `[journal] gate_log`, when the gate ran before a later commit of the Journal
   alone, name its commit: `--head <hash>`.

2. Present it TL;DR first: the Autonomous implementation, verification and publication values with their
   reasons, then Autonomous completion with its own, then the table and the Notes block exactly as
   printed. Do not round, merge or reword the values, and never a number the
   report did not print - not from the conversation, not from memory, not estimated. A field the
   Journal cannot support reads `UNKNOWN` or `NOT RUN`; say so, do not fill it in.
3. Exit 3: say "this branch has no Journal, nothing to report" and stop. Exit 4: the Journal cannot be
   read - say so and name the file; do not repair it.
4. "What is behind X?" - list the Events behind that field and show their lines from the Journal:

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/journal/report.py" --events agent_self_fixes
   python "${CLAUDE_PLUGIN_ROOT}/journal/report.py" --json
   ```

   An unknown field exits 2 and lists the allowed field names.

How each field is computed (stale final build or review, GUI acceptance, the 30-minute idle gap): the
plugin's `journal/README.md`, section "The report", and the page the project's notes name.
