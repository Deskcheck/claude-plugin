---
name: journal
description: Use to keep the telemetry Journal of the developer's branch - start it before the first investigation step, record Iterations, Self-fixes, Human interventions and reviews (hooks record builds, tests, gates and commits). Triggers on "start a Journal", "record this in the Journal", /deskcheck:journal, and the SessionStart telemetry line.
---

# Journal

One Journal per branch, an append-only file of Events: `<dir>/<branch>.jsonl`, where `<dir>` is the
`[journal] dir` of the project's `deskcheck.toml` (`status` prints the path). Only the plugin's helper,
`journal/cli.py`, writes it: it checks each Event, gives it the next id and the current time, and prints
the id. Never edit, rewrite or delete the file - the guard hook refuses it. An Event stays as recorded:
there is no way to void or re-type one, so record carefully. A Journal lost anyway (deleted, rolled
back, cut) comes back from its shadow copy under the git common dir with a `gap` Event on the next tool
call. To stop recording on purpose, the developer deletes the Journal and its shadow
`<git common dir>/deskcheck-journal/<branch>.jsonl` (or the `[journal] shadow_dir` folder, when one is
set) in one command in a terminal (two separate deletes: a hook in between brings the first back).

The Journal has uncommitted lines after every commit (its `commit` Event), so the guard refuses a
whole-tree rollback (`git stash`, `reset --hard`, `checkout .`). Keep the Journal out instead:
`git stash push -u -m <tag> -- . ':!<dir>'`, `git restore -- . ':!<dir>'`. After the developer's own
`git stash` in a terminal the backstop restores the Journal, so a bare `git stash pop` refuses. Then, in
the terminal:

```bash
git commit -m "Journal" -- <dir>
git stash pop                                   # CONFLICT on the Journal only
git checkout HEAD -- <dir>                      # the committed Journal holds every Event
git stash drop && git reset -q
```

The Journal is optional: a project with a `deskcheck.toml` turns it on with a `[journal]` table in that
file (or in the `deskcheck.local.toml` beside it); a checkout with no `deskcheck.toml` puts that table in
`.deskcheck/journal.toml` at its root instead. A machine records it only where a local file -
that one, or `%ProgramData%\Deskcheck\deskcheck.local.toml` - says `record = true` in its `[journal]`
table. It runs on Python 3.11 or later, which Deskcheck needs for nothing else but the fleet's host
rule. Without Python the plugin's hooks do nothing and record nothing. A machine that records it: before
the Start, see whether Python is there:

<!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckPrerequisites.ps1" -Mode Show
```

The `python` part of `parts` `present`: go on. Not present and its `install` null: say to install Python
3.11 or later from python.org, and stop. Otherwise ask once with `AskUserQuestion` whether to install it in
the developer's profile, then:

<!-- allowed: powershell -NoProfile -ExecutionPolicy Bypass -File -->
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/setup/Get-DeskcheckPrerequisites.ps1" -Mode Install -Parts 'python'
```

A no: say that the Journal records nothing without Python, and stop. `setup.install_failed`: report its
`details`, and stop. `setup.path_shadowed`: Python is installed, but an older one comes first for every new
program; report its `message` and `details.path`, and stop. Installed: the running Claude Code does not
see a new Python, so its hooks would record nothing. Say to restart Claude Code now and then run this
skill again; stop.

## Start - before the first investigation step

1. **The project's notes.** The `[agent] notes` key of the project's `deskcheck.toml` names its notes
   file, relative to the folder that holds `deskcheck.toml`. Read its Journal part first: when the
   project keeps a Journal, its Branch-ownership procedure and its pages on the Event kinds. Follow it,
   and stop where it says so. No notes: go on with the steps below.
2. `python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" status` - `recording: true` means the Journal or its
   shadow exists: continue in it, never start a second Journal (also after a context reset, in a new
   session, in a subagent). Exit 3 means this machine records nothing here: do nothing, and say nothing.
   With `[journal] auto_start = true` the hooks start the Journal themselves, at session start or at
   the first edit or commit on a branch still without one (a late start when work is already there); the
   SessionStart line then says `Journal started`: continue in it, skip steps 3-6. A branch with an
   `auto_start_skip` prefix (a land line) gets none: do not start one there.
3. Decide ownership once, by the project's Branch-ownership procedure (the SessionStart telemetry line
   names its page, `[journal] ownership_doc`), never by the git author. A colleague's branch, or no
   clear owner: no Journal, and say nothing about telemetry. The developer can still start one by
   naming this skill.
4. No Journal for a read-only question, and never on the default branch (`[journal] default_branch`;
   the helper refuses it too).
5. Late start? `git rev-list --count <default branch>..HEAD` above 0 or any line from
   `git status --porcelain` means work already happened: start with
   `--late --reason "<what was already there>"`.
6. Start, then confirm in one line: `Telemetry: Journal started for <branch> (Event 1).`

## Record - as it happens

| When | Type (extra flags) |
|---|---|
| a new attempt at the task after a failed build, test, gate or review | `iteration` |
| you found and fixed your own mistake without being told | `self-fix` |
| the developer supplied something you needed (not an approval) | `human-intervention --kind <kebab-token> [--message <id>]` |
| the developer reports a build you did not run (in the IDE) | `build --outside-agent true` |
| a code review starts / finds / fixes / iterates / ends | `review-start`, `review-finding`, `review-fix`, `review-iteration`, `review-complete` |
| no user-visible change, so no GUI acceptance | `not-applicable --what gui-acceptance` (the reason is the summary) |
| a rule, memory or wiki page was added from this work | `knowledge-captured --where <path>` |

- Facts record themselves - do not record them too: the facts hook writes `build`, `unit-test`,
  `commit`, `skill-start`, `subagent-start` / `subagent-stop` and `file-edit` from what ran (and stages
  the Journal before each commit; `file-edit` only from the file tools - after an edit by a shell command,
  rebuild, or the report keeps the earlier build as final), and the GUI gate leaves a run record
  (`.deskcheck/runs/<run-id>.json`)
  that the hooks import as `gui-test-start` and `gui-test` (agent `gui-runner`) with the gate's own
  verdict - at the next hook or session start, not at the gate's exit.
- Never record a `build`, `unit-test` or `gui-test` verdict by hand: the helper refuses it and the
  guard refuses `--agent gui-runner` / `--agent hook:...`. Run the build or the gate instead. The one
  exception is the developer's own IDE build, `build --outside-agent true`: its verdict is the one the
  developer stated - not stated is `UNKNOWN`, never `PASS`.
- An approval is not a Human intervention ("yes", "continue", "go ahead").
- `--message` is the id of the developer's `developer-message` Event (the timing hook writes it): the
  last one is the last line matching `developer-message` in the Journal.
- A review by you, or by a reviewer that got your brief, is `--independent false`.
- Summary: one line, at most 200 characters, no customer names, no machine paths.
- The `--kind` list: the helper's refusal of another value lists it. Where Iteration ends and Human
  intervention begins, with examples: the page the project's notes name.

```bash
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" status
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" start --agent claude-main
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" start --agent claude-main --late --reason "3 commits ahead of the default branch"  # instead, on a late start
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" record iteration --agent claude-main --summary "Second pass after the failed build"
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" record self-fix --agent claude-main --summary "Fixed the missing import"
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" record human-intervention --agent claude-main --kind implementation-guidance --summary "Developer named the module to change"
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" record build --agent claude-main --verdict PASS --evidence "Developer built the app in the IDE" --outside-agent true
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" record review-start --agent claude-main --independent false --reviewer claude-main --summary "Self-review of the diff"
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" record review-finding --agent claude-main --severity minor --summary "Unused variable in the new handler"
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" record review-fix --agent claude-main --finding 7 --summary "Removed the unused variable"
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" record review-complete --agent claude-main --verdict PASS --human-review-required false --summary "Diff matches the ticket"
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" record not-applicable --agent claude-main --what gui-acceptance --summary "Hook scripts only, no user-visible change"
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" record knowledge-captured --agent claude-main --where CLAUDE.md --summary "Added the late-start check"
python "${CLAUDE_PLUGIN_ROOT}/journal/cli.py" gap --agent claude-main --from 11 --reason "Python could not run for 20 minutes"
```

## Commit

Stage the Journal with every commit - the facts hook runs `git add <dir>/<branch>.jsonl` before each
`git commit`: the one file staged without being edited by you, the named exception to a rule that
stages only your own files. Stage it yourself if the hook did not (hook missing or failed). The
commit's own `commit` Event is written after it and reaches the pushed Journal with the next one.

## When the helper answers with an error

| Exit | Do |
|---|---|
| 0 | use the printed id |
| 2 | the Event was refused and nothing was written: fix the call (the message names the field and the allowed values) |
| 3 | recording is off (this machine does not record here, or no Journal): do nothing, say nothing |
| 4 | recording failed: warn the developer once, keep working, never start a second Journal; the helper adds a `gap` itself with the next good record |
| 5 | `start` refused: the Journal exists (continue in it), or the default branch / detached HEAD |

If Python itself could not run, record the span afterwards with `gap --from <last good id>`.

Outside a skill, where `${CLAUDE_PLUGIN_ROOT}` is not set, the helper is `journal/cli.py` in the folder
the plugin runs from; the guard's refusals name it as a path from the project's root, or whole when the
plugin is installed outside the project.
