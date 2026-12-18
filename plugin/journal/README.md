# The Journal module

An append-only, per-branch record of what an AI agent did on a branch, and the **Autonomy report**
computed from it on request. The report answers one question: how much did the agent need the
developer on this branch? Everything in it is computed from the Journal, never from memory.

The module ships inside the Deskcheck Claude Code plugin (`journal/`): Python 3.11, standard library
only. It is used only where a project opts in (see "Configuration"); elsewhere its hooks do nothing.

## What is in the folder

| Path | What it is |
|---|---|
| `cli.py` | The helper's command line: the only writer of a Journal. |
| `report.py` | The Autonomy report's command line. |
| `hooks/` | Entry points the plugin's `hooks/hooks.json` starts: `fastpath.py` (a cheap filter in front of the guard and the facts hook), `guard.py`, `facts.py`, `timing.py`. |
| `deskcheck_journal/` | The package: `helper`, `report`, `config`, `guard`, `shell` (the guard's shell reading), `facts`, `timing`, `silent` (the silent-hooks check), `skills` (the skill map), `summary` (the text check). |

The two skills that use it live in the plugin's `skills/`: `/deskcheck:journal` (start the branch's
Journal, record what the hooks cannot see) and `/deskcheck:autonomy-report` (run the report, present
it as printed).

## The Journal file

One JSON object per line, UTF-8 without a BOM, LF line ends, in `<[journal] dir>/<branch>.jsonl`; a `/`
in the branch name becomes `__`. A Journal is keyed on the **current** branch only, so a child branch
starts its own. Every Event has:

| Field | Meaning |
|---|---|
| `id` | 1..N, contiguous, no gaps; set by the helper. |
| `ts` | ISO-8601 with offset, non-decreasing; set by the helper from the clock, never by the caller. |
| `type` | One of the types below. |
| `agent` | Non-empty: who recorded it (the agent's name, `hook:<name>`, or `gui-runner` for an imported run). |
| `summary` | 1-200 characters, one line, checked (see "What a summary may hold"). Optional for a few types. |

An Event stays as recorded. There is no way to void or re-type one: a mistake is followed by a new
Event that says what happened, and the wrong one still counts.

### Event types

| Type | Written by | Type-specific fields (R required, O optional) |
|---|---|---|
| `feature-start` | `start` | `branch` R, `commit` R (full hash), `schema` R (1) |
| `late-start` | `start --late` | `reason` R |
| `iteration`, `self-fix` | the agent | none; `summary` required |
| `human-intervention` | the agent | `kind` R, `message` O (id of a `developer-message`) |
| `gap` | the helper, or the agent | `from` R (last good id), `reason` R |
| `build`, `unit-test` | the facts hook | `verdict` R, `evidence` R; `build` also `outside_agent` O |
| `gui-test-start`, `gui-test` | `import-runs` | `suite` R, plus `queued_at` R / `verdict`, `failure_kind`, `evidence` R; `run`, `started_at`, `finished_at`, `exit_code`, `start` O |
| `commit` | the agent, the facts hook | `commit` R (full hash) |
| `skill-start` | the facts hook | `skill` R, `role` O |
| `subagent-start`, `subagent-stop` | the facts hook | `subagent` R |
| `file-edit` | the facts hook: the target of a file tool (Write, Edit, MultiEdit, NotebookEdit) | `file` R |
| `review-start` | the agent | `independent` R (bool), `reviewer` R |
| `review-finding` | the agent | `severity` R |
| `review-fix` | the agent | `finding` R (id of a `review-finding`) |
| `review-iteration` | the agent | none |
| `review-complete` | the agent | `verdict` R (`PASS` or `FAIL`), `human_review_required` R (bool) |
| `not-applicable` | the agent | `what` R (`gui-acceptance`); `summary` is the reason |
| `knowledge-captured` | the agent | `where` R (repo-relative path) |
| `host-exception` | the host rule (`hook:hostrule`) | `action` R; `summary` required |
| `developer-message`, `turn-end` | the timing hook | none; time only, never the message text |

Enums: `verdict` is `PASS`, `FAIL`, `UNKNOWN` or `NOT RUN`; `failure_kind` is `none`, `product`,
`infrastructure`, `refused` or `unobserved` (and must agree with the verdict: `PASS` with `none`, `FAIL`
with `product`, `UNKNOWN` with `infrastructure` or `unobserved`, `NOT RUN` with `refused` or
`unobserved`); `severity` is `critical`, `major` or `minor`; `kind` of a human intervention is
`requirement-clarification`, `implementation-guidance`, `diagnosis-help`, `defect-report`,
`environment-fix`, `developer-review` or `decision`; `role` of a skill is `review`, `tdd`, `debugging`,
`plan`, `implement`, `verification`, `gui-gate`, `journal`, `report`, `other` or `unmapped`; `action` of a
host exception is `run`, `record`, `catalogue`, `check`, `locate`, `app-start`, `uia-dump`, `readiness-record` or
`plugin-enablement`.

**Tolerated legacy types.** A line of a type the module does not know (`correction`, for one) stays in
the file, is read as an unknown type and changes nothing: the report and the duplicate checks skip it. The
helper refuses to write one. A `gui-test-start` or `gui-test` Event without `run`, `started_at` and
`finished_at` reads like one with them.

A verdict (`build`, `unit-test`, `gui-test-start`, `gui-test`) is recorded only by its owner: the facts
hook for builds and unit tests, `import-runs` for GUI runs. The one exception is a build the developer
made in an IDE, which the agent records with `build --outside-agent true`. The helper refuses any
other writer.

A `host-exception` has one owner too: the host rule's PostToolUse records it, as `hook:hostrule`, once a
host GUI action the test author allowed in the host rule's prompt has run; its `ts` is when. The helper
refuses one from any other agent, so an agent cannot record an exception it was never given. A failure to
record leaves the usual gap marker and warning and never changes the tool call's result.

### What a summary may hold

A summary - and every other free text of an Event: evidence, suite, branch, agent - is refused when it
matches a machine path (a user profile, a work folder, a drive or UNC path, an install path on another
drive) or a credential (a password assignment, a GitLab or GitHub token, a private key), or a pattern the
project adds under `[journal.summary] patterns`. The refusal names the pattern, never the text.

## The helper

    python <module>/cli.py [--worktree <path>] <command> [options]

| Command | What it does |
|---|---|
| `start --agent <name> [--late --reason <text>]` | Creates the branch's Journal with its `feature-start` (the only command that may). Refused on the default branch and where recording is off. A start on a branch that already had commits or changes is a **late start**: its counts are lower bounds. |
| `record <type> --agent <name> [--summary <text>] [--<field> <value> ...]` | Appends one Event of an allowed type. |
| `gap --agent <name> --from <id> --reason <text>` | Appends a `gap`: a span the Journal could not see. |
| `status` | Prints the Journal's state as JSON: `branch`, `journal`, `recording`, `last_id`, `reason` (why nothing is recorded: `no_branch`, `no_journal`, `record_off`, `not_opted_in`, `no_config`, `unreadable`) and `expected` - whether the branch keeps a Journal at all (false on the default branch, a detached HEAD, a branch with an `auto_start_skip` prefix, whether `auto_start` is on or not, and a branch whose name a summary pattern refuses) and, where `reason` is `no_journal` and `expected` is true, `work` - whether the branch holds work yet (a branch with none gets its Journal at its first edit). A tool that looks for branches that lost their Journal reports one only where `reason` is `no_journal`, `expected` is true and `work` is not false. |
| `import-runs [--worktree <path>]` | Imports the GUI fleet's run records (`.deskcheck/runs/<run-id>.json`, `deskcheck.fleet-run/1`) as `gui-test-start` and `gui-test` Events. |

Exit codes: 0 done; 1 internal error; 2 invalid Event (nothing appended); 3 recording off; 4 recording
failed (a failure marker is set: warn once, keep working); 5 start refused. Every refusal writes one
JSON line to stderr: `{"code", "message", "details"}`.

## The report

    python <module>/report.py [--branch <name>] [--json] [--events <field>]

Prints the Autonomy report of the branch (the current one by default) and never writes. `--events
<field>` lists the Events behind one field. Exit codes: 0 report computed (integrity warnings are part
of it); 2 usage or unknown field; 3 no Journal; 4 Journal unreadable.

Fields, in report order: `autonomous_completion`, `total_time`, `active_time`, `agent_iterations`,
`build_attempts`, `gui_test_runs`, `agent_self_fixes`, `human_interventions`, `intervention_time`,
`regression_runs`, `regression_failures`, `final_regression`, `review_independent`,
`review_iterations`, `review_findings`, `review_fixed`, `human_review_required`, `final_review`,
`final_build`, `gui_acceptance`, `knowledge_captured`, `unrecorded_reviews`.

How to read it:

- `autonomous_completion` is **YES** only when the final build, the final review and GUI acceptance (or
  a `not-applicable` Event with its reason) all pass. Any FAIL or NOT RUN makes it **NO** before an
  UNKNOWN is considered.
- A build or review followed by an iteration or a file edit is stale and reads NOT RUN. A self-fix does not make it
  stale: it records a fix already made, and that fix's file edits do. A `file-edit` comes from the file tools only:
  an edit made by a shell command (`sed`, `Set-Content`, an edit script, `git apply`, `git checkout`), by the IDE
  or by another program leaves none, so a build before it still reads PASS. Rebuild after such an edit.
- The final build is the last build of `[journal] main_app`; with none configured, the last build of any
  project.
- Active time drops every gap over 30 minutes and the GUI queue waits.
- An intervention's duration is the time of the linked `developer-message` minus the preceding
  `turn-end`, capped at 30 minutes, and UNKNOWN without the link.
- `unrecorded_reviews` counts review skills started outside an open review with no `review-start`
  after them: a review ran, its Events were not recorded.
- The Notes block always says that the latest commit's own Event may be missing from a pushed Journal
  and that append-only is enforced locally only.

The report's bytes carry CRLF line ends on every platform (`report.py` writes them itself), so a hash of
printed report bytes taken as evidence reproduces on any machine.

## Hooks

The plugin's `hooks/hooks.json` starts the module's hooks from the plugin's own folder
(`${CLAUDE_PLUGIN_ROOT}/journal/hooks/...`); a project's settings register none.

| Hook | Events | What it does |
|---|---|---|
| guard (`guard.py`) | PreToolUse on file tools and shell tools | Refuses writes, copies or moves onto, deletes and git rollbacks of a Journal or its backup copy, and a whole-tree rollback while a Journal has changes git has not committed (`git clean -x` / `-X` and `git stash --all` / `-a` also while a Journal is git-ignored). In a repository other than the checkout's own it runs no git: it reads the answer from that repository's git files (index, HEAD, objects, ignore rules), and asks (`ask`) when they cannot give it. The refusal is a PreToolUse `deny` decision (JSON on stdout, **exit 0**) - not exit 2, so do not "fix" it. It also refuses the helper run with an agent name reserved for the hooks or the GUI runner. |
| facts (`facts.py`) | PreToolUse, PostToolUse, PostToolUseFailure, SubagentStop | Records builds, unit-test runs, commits, skill and subagent starts and file edits; stages the Journal before each commit made in its own checkout (a commit that runs in another one, through `git -C <dir>` or after a `cd <dir>` still in force, stages nothing here; a commit whose directory cannot be read - a variable, `git --git-dir` / `--work-tree`, a git that does not answer - stages as one made here); with `auto_start`, starts a branch's missing Journal after a file edit or before a commit (above). A run whose exit code is not the command line's (piped, chained, negated, in an `if` or loop body) is UNKNOWN. In PowerShell, output stages after a run keep its verdict, since the tool's exit code is `$LASTEXITCODE` at the end: `Select-Object`, `Select-String`, `Out-*`, `Format-*`, `Sort-Object`, `Measure-Object`, `Write-Output`, `Write-Host` (and their aliases), a plain string or a `$variable` (`build | Select-Object -Last 8; "exit=$LASTEXITCODE"`); `ForEach-Object`, `Where-Object`, `Tee-Object` or another program after it still make it UNKNOWN, and so does such a stage whose words run something (`$(...)`, a `(...)` group, a `{...}` block, `&`) or that stops the pipeline early (`Select-Object -First`, `-Index`, `-Wait`; `Select-String -Quiet`, `-List`). A run launched in the background records nothing at launch: a pending record in the state folder (named after its session's transcript) waits for the task's `<task-notification>` as delivered to that session (failed: FAIL; completed: PASS, or FAIL with an exit code other than 0; anything else: UNKNOWN; only the exit code that ends the summary counts; evidence `<evidence> (background, exit code N)`). One still pending when its session ends, or a day after its launch, is recorded UNKNOWN `background`. The Fact goes to the Journal of the branch checked out when the run is resolved: a run resolved after a branch switch lands in the new branch's Journal (a known limitation). |
| timing (`timing.py`) | SessionStart, UserPromptSubmit, Stop, SessionEnd, AskUserQuestion | Session-start hint (or, with `auto_start`, the Journal's start, above), the line about a plugin copy older than its marketplace's, and a `gap` when the hooks were silent since the last Event (below); stamps each developer message and each turn end (time only, never the text). A `<task-notification>` prompt is no developer message: it records the Fact of the background run it names. Stop and SessionStart read the session transcript for notifications of pending background runs, the facts hook does so after each tool call while one waits; SessionEnd reads it once more and records the session's runs still pending as UNKNOWN `background`. |
| `fastpath.py` | in front of guard and facts | Decides from the command text alone whether the hook can act, so an ordinary call costs no import and no process. |

Hooks stay cheap: no git call and no process spawn per hook call.

**`[journal] auto_start = true` starts the Journal without the Agent.** At session start (timing), and, on a branch
still without a Journal (one made after the session started, say), after a file edit (in the checkout that holds the
file) or before a `git commit` (facts), a branch that is not the default one, has no `auto_start_skip` prefix and
has no Journal or backup copy gets one, wherever this machine records: `feature-start`, and `late-start` (reason
`[journal] auto_start: work on the branch before its Journal started`) when the branch already holds a commit its
default branch (`origin`'s copy first) has not, or an uncommitted change other than the edit that called the start
and other than a file in the Journal folder (another branch's Journal changed before a branch switch); an untracked
file counts, a leftover one too. Only that start asks git; a refused start leaves a marker in the state folder and
the hooks do not try that branch in that checkout again. The branch-ownership check does not apply. The
session-start line then says `Journal started for <branch> ([journal] auto_start)`. Off: the hint asks the Agent to
start one, as before.

**A stale plugin copy is named at session start, on every machine.** Claude Code runs the plugin from its copy under
`plugins/cache/<marketplace>/<plugin>/<version>`; a marketplace that moved on does not move it. The session-start
line says so when the copy's version is lower than the one the marketplace's files give, or, at the same version, when
the plugin's folder in the marketplace's git checkout differs at `HEAD` from the commit the copy was made from
(`gitCommitSha` in `installed_plugins.json`; two git calls), and names `/plugin update`.

Each command line starts its script only when the script is there, and only with a Python that is not the
Windows Store alias:
`[ ! -f "<script>" ] || ! hash python 2>/dev/null || { <not the Store alias>; exec python "<script>" ...; }`
(the full test is in `hooks/hooks.json`). Without Python every line exits 0 and prints nothing. Python exits 2 when it cannot open a script, and exit 2
blocks the tool call, the prompt or the stop; a session whose plugin folder is gone would be stopped at every
step. None of these hooks blocks with exit 2 on purpose. `exec`, not `|| true`: Git Bash, which runs the hooks
on Windows, forks for a command list that does not end in a lone command, at a cost on every hook call.

**Restart after the hooks change.** Claude Code loads plugin hooks only at session start. A session that is open when
a checkout takes the hooks (a merge, a pull, a plugin update) records nothing from then on and writes no `gap`:
restart every session of that checkout (or run `/reload-plugins` and check that the next Event records). A restarted
session records the lost span itself when the stretch from the last Event to the restart is 6 h or more and prompts
went unstamped in it (below); otherwise - a shorter span, `/reload-plugins`, nothing typed but messages during a turn
or slash commands, an Event recorded inside it - record it once with `gap`.

**A silent stretch is recorded at the next session start.** At SessionStart the timing hook looks at the stretch from
the Journal's last Event to now. When it is 6 h or more and a prompt the Developer typed on the branch inside it has
no `developer-message` within 10 s, the hook records one `gap` (`from` that last Event, `reason` starting
`hooks silent from`) and says so in one line of Agent context. The prompts come from the transcripts in the folder of
the session's own transcript, written since the stretch began, and are read only when the stretch is 6 h or more;
their text is never kept. A typed prompt is an entry no `origin` names as someone else's, whose text is not a
compaction summary, an interrupt, a message sent during a turn or a tag Claude Code writes (a slash command's lines
among them). The check runs before the session start records its own Events (imported runs, background Facts).

### The backstop

No guard that reads shell text can fail closed, so every write also copies the Journal to
`<git common dir>/<[journal] shadow_dir>/<branch>.jsonl`. After each shell or file tool, at session start and on each
developer message the hooks restore a Journal that is missing, shorter or changed from that copy, and record a `gap`
for the restore. A branch deleted and created again under the same name is a new branch: when it holds no Journal, or
one that began otherwise, and git's reflog says the branch was created after the copy's `feature-start`, the copy is
not restored but renamed to `<file>.replaced-<local time>[-<n>].jsonl` beside it (logged in `shadow-migration.log`);
the branch keeps the Journal it holds, or has none until one is started. A copy held open by another process stays
where it is (logged) and the next hook tries again; meanwhile, on a branch with no Journal, each record fails
(`journal.unreadable`, the warning once per session), and once the copy is set aside recording stays off until a
Journal is started. A branch checked out again from its remote brings its committed Journal back, and its copy still
restores the Events after the last commit. To stop recording on purpose, delete the Journal **and** its backup copy. A
copy left under a folder named in `legacy_shadow_dirs` moves to the configured folder once.

## Configuration

The settings are the `[journal]` tables of `deskcheck.toml` (the project) and `deskcheck.local.toml`
(the machine's `%ProgramData%\Deskcheck\` file, then the project root's). A project uses the Journal by
having a `[journal]` table, which may be empty. A checkout with no `deskcheck.toml` (one the Runner does
not test, such as the Deskcheck repository itself) puts that table in `.deskcheck/journal.toml` at its
root: the Journal alone reads it, in `deskcheck.toml`'s place and by the same rules (`record` in it is
dropped), and ignores it wherever a `deskcheck.toml` exists. Keys:

| Key | Default | Meaning |
|---|---|---|
| `dir` | `.deskcheck/journal` | Folder of the Journals, relative to the project root. |
| `record` | `false` | **Local files only.** Recording is on for this machine; without it the hooks do nothing at all. A project cannot switch it on for everyone who checks it out. |
| `default_branch` | `origin/HEAD`, else `main`, else `master` | The protected branch: no Journal there. |
| `branch_sample` | `x-1-y` | An example branch name of the project's scheme, for messages and the guard's file-name matching. |
| `shadow_dir` | `deskcheck-journal` | Folder name inside the git common directory for the backup copies. |
| `legacy_shadow_dirs` | none | Backup folder names an earlier configuration used. |
| `regression_suite` | `enrolled` | The GUI suite whose runs count as regression runs. |
| `main_app` | none | The project the final build is taken from. |
| `skill_map` | the module's neutral map | A JSON file mapping skills to roles. |
| `ownership_doc` | none | A document that explains who may start a Journal; the session-start hint names it. |
| `auto_start` | `false` | `true`: the hooks start the branch's Journal themselves (above). |
| `auto_start_skip` | none | Branch name prefixes of branches that keep no Journal, `auto_start` or not (land lines: `["land/"]`). |
| `[journal.facts] build`, `unit_test` | built-in words | Words that make a shell command a build or a unit-test run; they add to the built-ins. |
| `[journal.summary] patterns` | none | Extra regular expressions a summary is refused for. |

The full table, the cache, the runner fallback and the environment variables (`DESKCHECK_JOURNAL_RUNNER`,
`DESKCHECK_JOURNAL_STATE_DIR`) are described in the Deskcheck configuration document. Hooks read a
cached copy of the resolved settings from the state folder and never start the runner on an ordinary
call.

## Blind spots

- A build in an IDE is invisible: record it with `build --outside-agent true`; the build attempts then
  read UNKNOWN.
- Hand edits and other sessions' edits are not detected.
- A history rewrite of the branch can remove Events; nothing outside the machine checks, and append-only
  is enforced locally only.
- A skill that a plugin update renamed records as `unmapped` until the skill map is updated; the report looks
  an `unmapped` skill-start up again in the map it reads (any other recorded role stands). A skill of a folder below
  the root, which Claude Code names `<folder path>:<skill>` (a worktree's, a package's), takes the role the map
  gives `<skill>`; a one-segment folder (`apps:deploy`) looks like a plugin prefix and stays
  `unmapped`, as does a path that holds a `:` of its own.
- A session open when the plugin hooks arrive records nothing until restarted (see "Hooks").
- The reverse: a checkout, reset or bisect of a commit without the plugin copy, or a sync that removes a
  renamed hook script (`Sync-ProjectPlugin.ps1` deletes a file the source no longer has), takes a script
  away under a running session, which keeps the hooks.json it loaded. Its hooks then exit 0 without
  running, so work goes on, but nothing records and no `gap` is written: restart the session; record the lost
  span with `gap` unless the restarted session recorded it (6 h or more with unstamped prompts, see "Hooks").
- An interrupt (Esc during a turn) fires no hook: it is never stamped, and the silent-hooks check does not
  count it.
- The silent-hooks check sees only the stretch up to the session that starts after it: a stretch the hooks closed
  themselves in a running session (`/reload-plugins`, `record` turned back on, settings readable again) is not
  recorded, nor one shorter than 6 h. Any Event ends the stretch, also one the hooks did not write (the Agent's own
  record through the journal skill, a GUI run): a silence with such Events in it is missed. It does not count a
  message sent during a turn or a slash command, so a silence with only those in it is missed. It sees only the
  transcripts of sessions started in the same folder as the one that starts: a session started in a subfolder, or one
  that moved into a worktree, keeps its prompts elsewhere. Two sessions that start at the same moment can both record
  the gap.
- A branch re-created under its old name still gets the old Journal back when git cannot tell it is new: its
  reflog lost the creation entry (expired), the reflog is off (`core.logAllRefUpdates`), it was made by
  `git fetch origin x:x`, or by renaming (`git branch -m`) a branch created before the copy began. Copies set aside
  are kept beside the backup copies until removed by hand.
- A Journal started on a branch that already had commits or changes is a late start; its counts are
  lower bounds.
