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
| `deskcheck_journal/` | The package: `helper`, `report`, `config`, `guard`, `shell` (the guard's shell reading), `facts`, `timing`, `silent` (the silent-hooks check), `skills` (the skill map), `summary` (the text check), `setaside` (the leftovers of a landed branch). |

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
| `repro` | the agent | `platform` R (where it showed: a lane, a CI runner), `run` R (the id of the fleet run or the CI pipeline that shows it: letters, digits, `.`, `_`, `-`, at most 100); `summary` is the symptom. A failure seen without such a run is no `repro` |
| `human-intervention` | the agent | `kind` R, `message` O (id of a `developer-message`) |
| `gap` | the helper, or the agent | `from` R (last good id), `reason` R |
| `build`, `unit-test` | the facts hook | `verdict` R, `evidence` R; `build` also `outside_agent` O |
| `gui-test-start`, `gui-test` | `import-runs` | `suite` R, plus `queued_at` R / `verdict`, `failure_kind`, `evidence` R; `run`, `started_at`, `finished_at`, `scope`, `exit_code`, `refusal`, `start` O |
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
| `host-exception-asked` | the host rule (`hook:hostrule`) | `action` R; `summary` required |
| `host-exception` | the host rule (`hook:hostrule`) | `action` R; `summary` required |
| `developer-message`, `turn-end` | the timing hook | none: only the time and [where it came from](#where-a-hooks-event-came-from), never the message text |

Enums: `verdict` is `PASS`, `FAIL`, `UNKNOWN` or `NOT RUN`; `failure_kind` is `none`, `product`,
`infrastructure`, `refused` or `unobserved` (and must agree with the verdict: `PASS` with `none`, `FAIL`
with `product`, `UNKNOWN` with `infrastructure` or `unobserved`, `NOT RUN` with `refused` or
`unobserved`); `severity` is `critical`, `major` or `minor`; `kind` of a human intervention is
`requirement-clarification`, `implementation-guidance`, `diagnosis-help`, `defect-report`,
`environment-fix`, `developer-review` or `decision`; `role` of a skill is `review`, `tdd`, `debugging`,
`plan`, `implement`, `verification`, `gui-gate`, `journal`, `report`, `other` or `unmapped`; `action` of a
host exception is `run`, `record`, `catalogue`, `check`, `locate`, `conformance`, `app-start`, `uia-dump`,
`readiness-record` or `plugin-enablement`; `refusal` of a `gui-test` is `unknown-name`, only with exit code 1 and the
verdict `NOT RUN`.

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

A `host-exception-asked` is the question itself, written by the same owner when the prompt is about to be shown.
The two Events of one call have the same `tool_use_id`; without that field there is no pair, and none is guessed.

- **Asked and used:** the test author allowed the call and it ran, whatever its result.
- **Asked, not used:** not known to have run. The prompt was declined or is still open, another hook or a deny rule
  refused the call, the session ended, or the use was not recorded in this Journal. A question is never a use. A
  declined question stays in the committed Journal.
- **Used, not asked:** a use: a Journal from before this type, a question that could not be recorded (or not in the
  hook's time), or a call that switched the branch, whose question is in the other branch's Journal.

Each of the two is recorded once per `tool_use_id`, also when two copies of this version of the plugin run the
hooks. An older copy beside it has no such check, so one call can then have two uses.

### Where a hook's Event came from

An Event a hook writes from a call ends with these optional fields. A field that is absent is unknown: none is guessed
or copied from an earlier Event, and `schema` stays 1. A reader ignores a field it does not know.

| Field | Meaning | On |
|---|---|---|
| `session_id` | The Claude Code session. | every such Event |
| `tool_use_id` | The tool call, the same id as in Claude Code's OpenTelemetry events. | Events of a tool call |
| `model` | The model that made the call, as Claude Code names it (a subagent's own in a subagent). | where the hook's payload names it |
| `effort` | The effort level of the call. | where the hook's payload names it |
| `cli_version` | The Claude Code version: that of the transcript line that holds this very call. | Events of a tool call whose line is found in the last 256 kB of the transcript (a longer line is not) |

- The command line refuses these fields; only the hooks give them.
- Each value is a token of at most 100 characters. Another value is dropped and the Event is recorded without it. So is
  a value that holds a pattern a summary may not hold (below), and a `model` that holds an ARN or 12 digits in a row,
  since those name the AWS account.
- Any other `model` is committed as it is, also a name your organization gave its own deployment. To keep such a name
  out, add a pattern for it under `[journal.summary] patterns`.
- A run or a `git commit` in the background keeps the values of the call that launched it.
- Without them: the Events an agent records, imported GUI runs, `gap`, and a Journal's first Event (`feature-start`,
  `late-start`).

### What a summary may hold

A summary - and every other free text of an Event: evidence, suite, scope, branch, agent, platform, a `repro`'s
run - is refused when it matches a machine path (a user profile, a work folder, a drive or UNC path, an install path on another
drive) or a credential, or a pattern the project adds under `[journal.summary] patterns`. The refusal names
the pattern, never the text. A credential is:

- a value of 6 characters or more under a password's or passphrase's name, or of 8 or more, not digits only, under a token, secret,
  API key, access key, private key or account key name, in one of two forms: `name=value` with no blank around the `=` (the value
  bare or in quotes), and a JSON member (`"name": "value"`). A quote that never closes counts, up to the first blank;
  one that closes anywhere later in the text holds a value with a blank in it, and passes.
  The name may be part of a longer one (`DB_PASSWORD_2`, `SECRET_KEY`);
- the password of a URL's `user:password@`, unless it is a placeholder or one of the words password, passwd, pass, pwd, pw, token, redacted;
- a GitLab or GitHub token, a private key, a Deskcheck license key, a JSON web token, and the keys of AWS, Slack,
  OpenAI, Anthropic, Stripe, Google, npm, PyPI and NuGet.

Under a name these are no value and pass: a placeholder (what starts with `$`, `%`, `{`, `(`, `[`, `<` or `*`; `...`, `xxx`, `YOUR_...`)
and the words redacted, required, optional, missing, undefined, expected, default and string; and, where no quotes stand around it, code: a
call or an index (`os.getenv("PW")`), a dotted name that ends in a credential's name (`self.token`), `localhost`, a path that starts with
`./`, `../` or `~/`. Under a token's, secret's or key's name also a word that ends in a credential's name (`accessToken2`, and so
`supersecretkey` too: write no such value), a dotted name with no digit, a path that starts with `/` and the name of a source, text, key or
certificate file (`SecretKeys.cs:9`, `server-1.pem`, `server-1.key`).

Every other form may be prose and passes, so it is for the writer to leave a secret out of it: `password: hunter22` and
`password = hunter22`, an option followed by a blank (`--password hunter22`), an `Authorization` header or a bare `Bearer`, a quoted value
with a blank in it, a name outside the list or followed by another word (`smtp_pass=...`, `DB_PASSWORD_PROD=...`; only the runner's own
`DESKCHECK_DB_PASSWORD_<LOGIN>` and `DESKCHECK_SIGNIN_PASSWORD_<USER>` are read with any word behind them), and a password that looks like
a placeholder or code (`password=$Hunter2222`). The config guard follows another rule, for TOML values: `config.py`,
`holds_credential`.

## The helper

    python <module>/cli.py [--worktree <path>] <command> [options]

| Command | What it does |
|---|---|
| `start --agent <name> [--late --reason <text>]` | Creates the branch's Journal with its `feature-start` (the only command that may). Refused on the default branch and where recording is off. A start on a branch that already had commits or changes is a **late start**: its counts are lower bounds. |
| `record <type> --agent <name> [--summary <text>] [--<field> <value> ...]` | Appends one Event of an allowed type. A `review-complete` on a branch with no GUI acceptance is recorded, and one JSON line on stderr (`journal.no_gui_acceptance`) says so. |
| `gap --agent <name> --from <id> --reason <text>` | Appends a `gap`: a span the Journal could not see. |
| `status` | Prints the Journal's state as JSON: `branch`, `journal`, `recording`, `last_id`, `reason` (why nothing is recorded: `no_branch`, `no_journal`, `record_off`, `record_unknown` - the project root's `deskcheck.local.toml` sets `record` and the repository's index cannot be read to tell whether the repository brings it, or the machine's file decides and its `record` cannot be read (a typo in the file, with no good settings before it), `not_opted_in`, `not_own` - a checkout that is not the project's own, or a folder named through a link off the project's spelling, `no_config`, `unreadable`) and `expected` - whether the branch keeps a Journal at all (false on the default branch, a detached HEAD, a branch with an `auto_start_skip` prefix, whether `auto_start` is on or not, and a branch whose name a summary pattern refuses) and, where `reason` is `no_journal` and `expected` is true, `work` - whether the branch holds work yet (a branch with none gets its Journal at its first edit). A tool that looks for branches that lost their Journal reports one only where `reason` is `no_journal`, `expected` is true and `work` is not false. |
| `import-runs [--worktree <path>]` | Imports the GUI fleet's run records (`.deskcheck/runs/<run-id>.json`, `deskcheck.fleet-run/1`) as `gui-test-start` and `gui-test` Events. |
| `set-aside --branch <name> [--head <sha>]` | Sets the leftover Journal of a landed branch aside: [After a branch landed](#after-a-branch-landed). |

Exit codes: 0 done; 1 internal error; 2 invalid Event (nothing appended) or a wrong call; 3 recording off; 4 recording
failed (a failure marker is set: warn once, keep working); 5 `start` or `set-aside`
refused. Every refusal writes one
JSON line to stderr: `{"code", "message", "details"}`.

## The report

    python <module>/report.py [--branch <name>] [--head <commit>] [--json] [--events <field>]
    python <module>/report.py --journal <file> [--through-event <n>] [--json] [--events <field>]

Prints the Autonomy report of the branch (the current one by default) and never writes the Journal. `--events
<field>` lists the Events behind one field. Exit codes: 0 report computed (integrity warnings are part
of it); 2 usage, unknown field, or no Event `<n>` in the file; 3 no Journal; 4 Journal unreadable.

`--journal <file>` reports on that Journal file instead, wherever it is, and `--through-event <n>` ends the report at that
Event, as if the Journal ended there: a figure quoted from a report can be computed again later from the same file and
Event. With `--json` the answer's `span_bytes` is the length of what was read, from the file's start: to keep exactly the
reported Events, copy that many bytes. No run record of a checkout is read, only the runs whose Events the file holds. Such a file is a copy, so no
verdict there but `autonomous_completion` can be YES. The checkout the report runs in, if any, still gives the settings.

Fields, in report order: `autonomous_completion`, `autonomous_implementation`, `autonomous_verification`,
`autonomous_publication`, `total_time`, `active_time`, `agent_iterations`,
`build_attempts`, `gui_test_runs`, `agent_self_fixes`, `reproductions`, `human_interventions`,
`intervention_time`, `regression_runs`, `regression_failures`, `final_regression`, `review_independent`,
`review_iterations`, `review_findings`, `review_fixed`, `human_review_required`, `final_review`,
`final_build`, `gui_acceptance`, `knowledge_captured`, `unrecorded_reviews`.

How to read it:

- `autonomous_completion` is **YES** only when the final build, the final review and GUI acceptance (or
  a `not-applicable` Event with its reason) all pass. Any FAIL or NOT RUN makes it **NO** before an
  UNKNOWN is considered. It rests on the Events alone and is tied to no commit and no checkout: it can be YES on a
  copy, and where `autonomous_verification` is not.
- An autonomy verdict that is not YES names every reason: in brackets in the table, under `reasons` with `--json`. A YES
  needs a record or git to show each fact below. A fact that is not shown makes the verdict UNKNOWN. A build or a
  review passes with the word `PASS` only, GUI acceptance also with NOT APPLICABLE.
- Two facts are needed for a YES of the implementation and of the verification alike:
  - **The live Journal.** The branch is checked out here, this machine records here, and no failed recording waits for its
    `gap`. Any other Journal is a copy that may end before a later record.
  - **A whole read.** The Journal begins with this branch's `feature-start`, its ids run 1..N, no time goes back or is
    missing, every line can be read, and there is no `gap`.
- `autonomous_implementation` is **NO** with a `human-intervention`, on a copy too. It is **YES** when the two facts above
  hold, the Journal holds the message that gave the task, work is recorded, there is no other `developer-message` (an
  approval and a guidance look alike) and no late start. The message that gave the task is the Journal's first
  `developer-message`, and only where the session-start hook started the Journal and no work and no `turn-end` stand
  before it. A Journal that the agent started, or a hook after an edit or before a commit, began inside a turn: the
  task's message came before it, so this field is never YES there.
- `autonomous_verification` judges the gate (with a `gate_log`, below; the final build without one), the final review
  and GUI acceptance. It is **YES** when the two facts above hold, all three pass for the code of the branch's tip as
  "Shown, or UNKNOWN" below says, no review was started after the last `review-complete`, no suite's last GUI run is a
  FAIL or ended without a verdict, no GUI run started after the last GUI verdict is still open, and every GUI run
  record was read. It is **NO** with a red gate, and with a FAIL or NOT RUN of one of the three where the live Journal
  goes on after what the tip holds.
- `autonomous_publication` is always **UNKNOWN** here: a Journal holds no landing.
- A build or review followed by an iteration or a file edit is stale and reads NOT RUN. A self-fix does not make it
  stale: it records a fix already made, and that fix's file edits do. A `file-edit` comes from the file tools only:
  an edit made by a shell command (`sed`, `Set-Content`, an edit script, `git apply`, `git checkout`), by the IDE
  or by another program leaves none, so a build before it still reads PASS. Rebuild after such an edit.
  For `autonomous_verification` git compares the code as well, with a `gate_log` and without one. With a `gate_log` it
  asks git alone; without one a record that is stale by its Events counts as NOT RUN there too.
- The final build is the last build of `[journal] main_app`; with none configured, the last build of any
  project.
- Active time drops every gap over 30 minutes and the GUI queue waits.
- An intervention's duration is the time of the linked `developer-message` minus the preceding
  `turn-end`, capped at 30 minutes, and UNKNOWN without the link.
- `reproductions` counts the `repro` Events and names the platform and run of each. It is a statement by the
  agent: neither the helper nor the report looks the run up or judges whether it came before the fix. No verdict
  and no other count depends on it; like any Event it can move the times.
- `unrecorded_reviews` counts review skills started outside an open review with no `review-start`
  after them: a review ran, its Events were not recorded.
- The Notes block always says that the latest commit's own Event may be missing from a pushed Journal
  and that append-only is enforced locally only.

The report's bytes carry CRLF line ends on every platform (`report.py` writes them itself), so a hash of
printed report bytes taken as evidence reproduces on any machine.

### The gate's run log

A gate is often started in a way that hides its exit code from the hooks (its output goes to a file, another command
follows), or runs on a branch that keeps no Journal. A project whose gate writes a run log of its own names it with
`[journal] gate_log`. The gate appends one JSON object per run; the report reads the file and never writes it:

| Field | Meaning |
|---|---|
| `v` | 1 |
| `head` | the full hash of the commit the run tested |
| `dirty` | whether a tracked file differed from that commit; leave the Journal's folder out, it changes after every commit |
| `full` | every step was selected; a selected step may still have been skipped |
| `completed` | the run reached its end |
| `exit` | its exit code: 0 is PASS, any other FAIL |
| `steps` | optional; the Notes give the `name` of each step whose `status` is `skipped` or that has a `notCovered` |

Only a run with `full` and `completed` true and `dirty` false counts, and the last such run of the commit decides. When
the log holds a later such run of another commit with the same files outside the Journal's folder, the last of those
decides, green or red, and the reason names its commit; it is UNKNOWN when git cannot compare the two and the answer
hangs on it. A line after the commit's last run that cannot be read (cut, or of another `v`) and a red run whose `head`
is no full hash may be such a run: UNKNOWN until a later green run on the same files. A line before the commit's last
run changes nothing. A red run git cannot place does not hide an older red one that nothing lifts: that is a FAIL. The
commit is the branch's tip, or the one whose hash `--head` gives. No log, a log that cannot be read, no such run, or a
`gate_log` that is set and refused is UNKNOWN with that reason: never PASS, and never the final build in its place.
Settings that cannot be read are UNKNOWN too, as nobody knows then whether they name a gate log.

**Shown, or UNKNOWN.** The verification is YES or NO only where git and the Journal show each fact. A fact they do not
show is UNKNOWN, and the reason names it. The same holds without a `gate_log`: the final build then takes the gate's
place and is judged like the review.

- **Where.** On the checkout the branch is checked out in. Anywhere else (another worktree, the default branch after a
  landing, a branch that is deleted) the Journal read is a copy that may end before a later record: UNKNOWN. On a machine
  that does not record, the Journal is a copy as well; only a red gate is a NO there.
- **The code.** A run counts when its commit has the tip's files: no file outside the Journal's folder differs between
  the two, and no tracked one differs on disk. The commit must hold this Journal, and the Journal read must begin with
  what it and the tip hold. So a run stays valid after a commit of the Journal alone (`--head <the gated commit>`). A land
  line's commit on a base that moved, a batch's head and the branch as it was before a rebase have other files: UNKNOWN,
  and the reason names one. A project whose gate runs only on such a commit gets no YES from this report.
- **The review, and the final build without a `gate_log`.** Each counts when it is later than the last commit of the
  branch that changes a file outside the Journal's folder. An earlier one does not count, and the reason names that
  commit: build and record the final check after the last fix is committed. A merge that brings the base's changes is such
  a commit. So is a commit made again by an amend or a rebase: its time is new, also when its code is not. Record the
  check again after it, or commit the Journal by itself. A review earlier than that commit is a missing one. A build
  earlier than it is UNKNOWN: it may have built the same code just before the commit, and git does not say so. The "Final
  build" row goes by the Events alone and can still read PASS there.
- **No later review.** A review skill, a `review-finding` or a `review-iteration` after the last `review-complete` is a
  review whose result is not shown: UNKNOWN until the next `review-complete`.
- **Every suite's last GUI run.** A suite whose last run is a FAIL, or gave no result (exit 70 or 71), keeps the
  verification from YES until a green run of the same suite (a single case is a suite of its own), by the time the runs
  ended; a green run of another suite and a `not-applicable` lift neither: UNKNOWN. So a red case is run again by
  itself, also when the whole suite is green after it. The "GUI acceptance" row and `autonomous_completion` go by the
  suite of the last GUI verdict alone.
- **A part of a suite is a suite of its own.** The `scope` of a `gui-test` is what the run's arguments say beyond the
  suite: the part of a sharded gate (`--shard 1/2`), the name of a `run list`, a case's `--database` or `--suite`,
  the word `suite` for a `run suite` of a list's name (`run suite enrolled`). Only a green run with the same suite and
  the same scope lifts a FAIL or a run without a result, so such a part is run again as that part: neither the whole
  gate nor a split into another number of parts lifts it. One exception: a `run case x` with nothing added that is red
  or gave no result is lifted by a later green run of that case with `--suite` or `--database`.
  `--retry`, `--pace`, `--build-marker` and `--shard 1/1` are no part of the scope. A scope that a free text may not
  hold (a path, say) is recorded as `scope text not recordable`, and nothing lifts such a run,
  except after an exit 2 (the next bullet). In "Final regression" and "GUI acceptance" a FAIL among the last runs of the
  suite's parts decides. A part without a result makes "Final regression" UNKNOWN; "GUI acceptance" does not show it,
  the verification does.
- **A command line the runner refused.** With exit 2 it ran nothing: it lifts no run, and any later run of the suite it
  names lifts it. A mistyped word in the place of the suite (`run enroled`) is recorded as a suite of that name, which no
  later run lifts. With exit 1 and the `refusal` `unknown-name`, the command named a list, a suite, a case or a database
  that the project does not have. Nothing ran, so the verdict is NOT RUN: an earlier FAIL of that suite stays, and any
  later run with a PASS or a FAIL, of whichever suite, takes its place. Any other refusal with exit 1 (a case that does
  not parse, say) is recorded like a failed check, so only the same command turned green lifts it, or for a plain
  `run case x` the exception above. An unknown name is recorded like that too when the runner, the fleet or
  the plugin that imports the record is older than 0.1.5. A `--process` in the runner's arguments leaves no record: the
  fleet refuses it (exit 71) before the run has one. Where nothing can lift a run, the verification cannot be
  YES on that branch any more, and after an exit 1 "Autonomous completion" can stay NO too: tell the reader why.
- **Only a run of tests is GUI acceptance.** The fleet records a capture (`catalogue`), a `check` and a `conformance` run
  too, with the suite `unknown`. Such a run is counted and shown, but says nothing of the product, green or red.
- **The question for the report.** The last developer message is not counted as guidance while nothing but this report's
  skill (by the project's skill map) and the records of GUI runs queued before the message stand after it. A run the
  message ordered is guidance. Once its turn has ended the message counts, so ask once, or run the report in a terminal
  before asking.
- **A record that is missing or failed** (no `review-complete`, a FAIL, no GUI acceptance) makes a NO only when the live
  Journal goes on after what the tip holds. A read that ends there may lack a later record: UNKNOWN. A `gap` or an
  unreadable line does not lift such a NO; the reasons name it. A GUI run record that was not read does lift the NO of
  the GUI acceptance: it may be the run asked for. Such a NO stands also when `--head` names a commit with other files
  than the tip.
- A question git does not answer is UNKNOWN.

What the report cannot see, so a YES can stand beside it:

- **The code a record is about.** Which commit the readers of a review read: a `review-complete` recorded after the last
  change counts whatever they read. A commit made before the review and brought to the branch after it (a fast-forward, a
  merge that takes the other side's files as they are). Which commit a GUI run tested: GUI acceptance is tied to no
  commit, so a run before the last change still counts.
- **Files git does not name as changed.** An untracked or ignored file, also in a submodule, and a tracked file marked
  `skip-worktree` or `assume-unchanged`; neither is `dirty` for the gate. Another file in the Journal's folder.
- **A GUI run that waits or was lost.** A run still queued for a lane, and one that started before the last GUI verdict and
  has no result (the Notes name that one). A run that ended before the Journal's first Event, and one on a detached HEAD.
- **A part of a gate that never ran.** One green part (`run enrolled --shard 1/2`) reads as a green run; the report does
  not look for the others. A suite that moved to another part since the FAIL, because the list, its cases or
  `suite-seconds` changed: run every part again then. A `gui-test` recorded before version 0.1.5 has no `scope`: there
  a green part still hides a red one, and a red one is lifted only by a run without a scope (a red case also by the
  exception above, whatever database it ran on).
- **What the fleet was told beside the run's arguments.** The run record does not hold `-ProjectRoot`, `-Process`,
  `-SeedVersion`, `-RunnerBin`, `-Group` or `-Vm` in a form the report compares. So a green run of one project hides a red
  run of the same suite name of another project in the same worktree, and so does a run on another executable, seed,
  runner or group of lanes.
- **A review no skill started** and the agent did not record: one a subagent made, say.
- **What a gate left out.** A skipped step, named in the Notes only. A partial or stopped red run after the green one.
- **Another clone.** A record that another clone of the repository holds and has not pushed is missing here. That can
  read NO, or YES where the missing record is an intervention, a message or a FAIL.
- **A folder that cannot be used.** Without a usable state folder a failed recording leaves no marker, so it is not seen. A
  folder of GUI run records that is there and cannot be listed reads as one that holds none.
- **A Journal cut back on disk** by a branch switch or a checkout of the file, and read before a hook restores it.
- **The developer's words that are no stamped prompt of this session:** given through another session, typed while the
  session stood in another checkout, or while the hooks were silent.
- **An intervention the agent did not record** and that came as no developer message; so also a commit or an edit the
  developer made on the branch by hand.
- **Guidance in the message that asks for the report,** when what the agent did on it left no Event.
- **A Journal the session-start hook started at a resume, a clear or a compaction.** It began inside the work, and its first
  message is still taken for the task's.
- **An edit by hand** of the Journal or of the log. The log is one user's file on one machine.
- **Two clocks.** A commit made elsewhere (a colleague's, a merge on the host's web page) carries that machine's time, and a
  review here is compared with it.
- **The landing:** its line, its gate, a conflict resolved there.

A case that is red by design, or was renamed or deleted while it was red, is never green again under its name: the
verification of that branch stays UNKNOWN.

Some records count by rule: a build the agent recorded for the developer's IDE (`outside_agent`); any project's last build
where none names `main_app`; a build PASS with a unit-test FAIL after it; a `review-complete` PASS with `human_review_required` true.

## Hooks

The plugin's `hooks/hooks.json` starts the module's hooks from the plugin's own folder
(`${CLAUDE_PLUGIN_ROOT}/journal/hooks/...`); a project's settings register none.

| Hook | Events | What it does |
|---|---|---|
| guard (`guard.py`) | PreToolUse on file tools and shell tools | Refuses writes, copies or moves onto, deletes and git rollbacks of a Journal or its backup copy, and a whole-tree rollback while a Journal has changes git has not committed (`git clean -x` / `-X` and `git stash --all` / `-a` also while a Journal is git-ignored). In a repository other than the checkout's own it runs no git: it reads the answer from that repository's git files (index, HEAD, objects, ignore rules), and asks (`ask`) when they cannot give it. The refusal is a PreToolUse `deny` decision (JSON on stdout, **exit 0**) - not exit 2, so do not "fix" it. It also refuses the helper run with an agent name reserved for the hooks or the GUI runner, and a file tool on a fleet run record (`.deskcheck/runs/<run-id>.json`, `[guard.run_record_refused]`): `import-runs` records its verdict as the GUI runner's. Deleting or moving a folder that is itself a repository (it holds a `.git`) is refused. One command passes: `rm -rf <full path>` or `Remove-Item -Recurse -Force <full path>`, alone, of a small plain `git init` folder in the temp folder. That folder is not the call's own checkout or the project and holds neither of them; it holds no Journal, Deskcheck settings, link or second repository; and the guard can look through it whole within 2 s and 5000 entries. A folder that only has some other repository below it is not looked through: deleting it passes. |
| facts (`facts.py`) | PreToolUse, PostToolUse, PostToolUseFailure, SubagentStop | Records builds, unit-test runs, commits, skill and subagent starts and file edits; stages the Journal before each commit made in its own checkout (a commit that runs in another one, through `git -C <dir>` or after a `cd <dir>` still in force, stages nothing here; a commit whose directory cannot be read - a variable whose value is not certain, a folder that does not exist, `git --git-dir` / `--work-tree`, a git that does not answer - stages as one made here); with `auto_start`, starts a branch's missing Journal after a file edit or before a commit (above). A run whose exit code is not the command line's (piped, chained, negated, in an `if` or loop body) is UNKNOWN. In PowerShell, output stages after a run keep its verdict, since the tool's exit code is `$LASTEXITCODE` at the end: `Select-Object`, `Select-String`, `Out-*`, `Format-*`, `Sort-Object`, `Measure-Object`, `Write-Output`, `Write-Host` (and their aliases), a plain string or a `$variable` (`build | Select-Object -Last 8; "exit=$LASTEXITCODE"`); `ForEach-Object`, `Where-Object`, `Tee-Object` or another program after it still make it UNKNOWN, and so does such a stage whose words run something (`$(...)`, a `(...)` group, a `{...}` block, `&`) or that stops the pipeline early (`Select-Object -First`, `-Index`, `-Wait`; `Select-String -Quiet`, `-List`). A run launched in the background, or a foreground command Claude Code moves there after its timeout (its PostToolUse carries `backgroundTaskId`, `backgroundOutputPath` or `timedOutAfterMs`), records nothing at launch when it has a task id: a pending record in the state folder (named after its session's transcript) waits for the task's `<task-notification>` as delivered to that session (failed: FAIL; completed: PASS, or FAIL with an exit code other than 0; anything else: UNKNOWN; only the exit code that ends the summary counts; evidence `<evidence> (background, exit code N)`). One without a task id is recorded UNKNOWN `background` at once. One still pending when its session ends, or a day after its launch, is recorded UNKNOWN `background`; where nothing is recorded by then, or the checkout is gone, it is dropped (the timing row). A `git commit` in the background waits the same way, without a task id too; when its task ends with any status, its session ends or a day has passed, its commits are read from git and recorded, each once in a branch's Journal (a commit already recorded in another branch's, or rewritten by a rebase after it was recorded, can come again: a known limitation). When the first `-m` of each commit the call makes in this checkout can be read, and each is in the subject of a commit made since the call began, only the commits whose subject holds one of them count, so a commit someone else made meanwhile is left out - and so is one the call made where its command line does not show it (`git commit -m work && ./release.sh`, a script that commits too: a known limitation). Otherwise - a file, an editor, a variable, a PowerShell escape or expression, a message the shell, a commit hook or a later `--amend` changed, a commit that failed - every commit made in the checkout until then counts as the call's. A call whose commits all run, provably, in another checkout waits for nothing here. Not recorded, known limitations: a commit still running when its session ends, one after which HEAD went back to where the call began (`git commit && git switch <the branch it started from>`), and one with 200 or more moves of HEAD after the call began. The Fact goes to the Journal of the branch checked out when the run is resolved: a run resolved after a branch switch lands in the new branch's Journal (a known limitation). |
| timing (`timing.py`) | SessionStart, UserPromptSubmit, Stop, SessionEnd, AskUserQuestion | Session-start hint (or, with `auto_start`, the Journal's start, above), the line about a plugin copy older than its marketplace's, and a `gap` when the hooks were silent since the last Event (below); stamps each developer message and each turn end (the time and where it came from, never the text). A message queued behind `/clear` fires the hook when it is typed and again when it runs in the new session, and nothing in the call tells the two apart: both are recorded, so such a message is counted twice. A message sent through Remote Control, or typed while the `/clear` is under way, fires the hook only when it runs, and is recorded once. A `<task-notification>` prompt is no developer message: it records the Fact of the background run it names. Stop and SessionStart read the session transcript for notifications of pending background runs, the facts hook does so after each tool call while one waits; SessionEnd reads it once more and records the session's runs still pending as UNKNOWN `background`, and the commits of its background calls as git has them. In a checkout that records nothing on its branch (`record` is off, the project has not opted in, or no Journal), or that is gone, a pending run is dropped after a day, with no Event; on a detached HEAD, or while the settings cannot be read, it waits. |
| `fastpath.py` | in front of guard and facts | Decides from the command text alone whether the hook can act, so an ordinary call costs no import and no process. |

Hooks stay cheap: no git call and no process spawn per hook call.

**What a hook call touches.** Each hook reads its payload once, at its entry (`deskcheck_journal/call.py`): the
call's subject is the repository at or above its folder - own or another, it decides what the guard refuses and
which Journals it lists - and its record is the project's own checkout it writes to and runs git in, or none. A
session whose folder is in no own checkout records nothing and runs no git there. A checkout is own when it is the
checkout of `CLAUDE_PROJECT_DIR`, or a worktree that repository's git dir lists (its `.git` file names a folder under
the common dir's `worktrees`, whose `gitdir` file names the checkout back); without `CLAUDE_PROJECT_DIR` the checkout
asked about stands for the project. Every file call goes through `pathgate`: the project's own checkout, its git common
dir and the state folders may be written, the plugin's folder, `%ProgramData%\Deskcheck` and the user's Claude Code
folder are read, and any other path is read only, as a plain drive path with no UNC, device or NT prefix and no link on
the way. `ownrepo` starts the only processes: git in an own checkout (git dir and work tree named, `core.fsmonitor`
off; `git.exe` from the first absolute `PATH` entry that holds one, never through an empty, `.` or relative entry - so
never from the hook's own folder unless an absolute entry names it - and never a `.bat`, `.cmd` or `.com`), the runner
for the settings with an own checkout as its folder, and the stale-copy check's git in the marketplace checkout Claude
Code's records name. The only functions that read and write their own files without the gate are the Journal writer's
in `helper` (the Journal, its backup copy, its lock, the state folder) and in `setaside` (the same Journal and backup
copy, and the copies in `kept/`), and the autonomy report's (`report`); a test holds that list, and another holds every
relation of two paths by their text outside the gate to its own named list.

**`[journal] auto_start = true` starts the Journal without the Agent.** At session start (timing), and, on a branch
still without a Journal (one made after the session started, say), after a file edit (in the checkout that holds the
file, when it is an own one) or before a `git commit` (facts), a branch that is not the default one, has no
`auto_start_skip` prefix and has no Journal or backup copy gets one, wherever this machine records: `feature-start`, and
`late-start` (reason `[journal] auto_start: work on the branch before its Journal started`) when the branch already
holds a commit its default branch (`origin`'s copy first) has not, or an uncommitted change other than the edit that
called the start and other than a file in the Journal folder (another branch's Journal changed before a branch switch);
an untracked file counts, a leftover one too. Only that start asks git; a refused start leaves a marker in the state
folder and the hooks do not try that branch in that checkout again. The branch-ownership check does not apply. The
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
among them). A message that waited in the queue counts at the time it was typed (`sentAtMs`), when the hook stamps
one typed in the terminal, and not at the time it ran; one without that time is left out. The check runs before the
session start records its own Events (imported runs, background Facts).

### A session started elsewhere

When this machine records no Journal in the session's own folder (the project's base checkout, say, on a branch
without one), the facts hook records a call in the project's own worktree it works in, when this machine records
there. A worktree is the project's own when it is the checkout `CLAUDE_PROJECT_DIR` names or a worktree of that
repository. A session started in another repository records nothing: no Fact, no Journal started, nothing staged and
no git run, whatever the call names. Start the session in the task's worktree.

| Call | Recorded there |
| --- | --- |
| An edit of a file in the project's own worktree | yes |
| A build, test run or commit whose folder, after the `cd` / `Set-Location` / `pushd` before it and its own `git -C`, is in the worktree (`export X=1; cd wt && dotnet build 2>&1 \| tail -5`, `Set-Location -LiteralPath wt -ErrorAction Stop; dotnet build`) | yes |
| A background run started that way | yes, when its notification comes |
| A call that works in another repository, or any call of a session started in one | no |
| Builds, test runs or commits in two checkouts | no |
| A folder named through a variable the same command sets (`W=<dir>; cd "$W" && dotnet build`, `$w = '<dir>'; git -C $w commit`): the assignment stands alone at the top of the command, the folder word is the variable alone or followed by `/...`, and between the two stand only other programs and the shell's `cd`, `pushd`, `popd`, `echo`, `pwd`, `test`, `[`, `true`, `false`, `:`, `exit`, `printf`, `set -e` (`-u`, `-x`, `-o pipefail`), `export NAME`, `read NAME`, `for NAME in` (PowerShell: only `git`, `dotnet`, `python`, `py`, `pytest`, `npm`, `npx`, `node`, `msbuild`, `cd` / `Set-Location`, `Push-Location`, `Pop-Location`, `if ($?) { }`) and further plain assignments | yes |
| `cd <dir> \|\| exit 1`, the `exit` alone up to the next `;` or line | yes |
| A folder named through any other variable: `cd "$X"` from the environment; any variable after another word of the shell (`eval`, `source`, `declare`, `[[`, a function, `case`), an expansion that can set one (`$((...))`, `${X:-none}`), a command in backticks or, in PowerShell, `$x = <another command>`; any in a command over 16384 characters; a use inside an `if` or loop body; `W=<dir> && ...`; a `cd "$W"` inside `{ }`; what follows the list of a `cd "$W"` that stands after `&&`, or the `\|\|` in `cd "$W" && dotnet build \|\| echo failed` | no |
| `~`, a folder that does not exist, or a `cd` that may not have run (`cd wt \|\| echo no`) | no |
| A `cd <dir>` written out whose `&&` list runs in the background (`cd wt && npm start & pytest`) or may not have run (`git fetch && cd wt; pytest`) | read as if the `cd` held (a known limitation) |
| A `cd` the hook cannot read: bash's `cd` alone or with two folders, an option or a PowerShell parameter it does not know or that names more than one (`-P`), `cd +`; everything after it | no |
| A path argument without a `cd` (`dotnet build wt/App.sln`) | no |
| A project's own `[journal.facts]` word (the built-in words count everywhere) | only in a session started in that checkout |

The guard, the timing hook's prompt and stop Events and the coverage probe read the session's folder only: start a
session in the worktree it works in for those.

### The backstop

No guard that reads shell text can fail closed, so every write also copies the Journal to
`<git common dir>/<[journal] shadow_dir>/<branch>.jsonl`. After each shell or file tool, at session start and on each
developer message the hooks restore a Journal that is missing, shorter or changed from that copy, and record a `gap`
for the restore. The backstop restores loss only: a Journal that grew by the next Events - whole, valid lines whose
ids go on from the copy's last one, as after a pull or a record made while the copy could not be written - is kept,
and the copy follows it; who appended them is not judged (Blind spots). A branch deleted and created again under the same name is a new branch: when it holds no Journal, or
one that began otherwise, and git's reflog says the branch was created after the copy's `feature-start`, the copy is
not restored but renamed to `<file>.replaced-<local time>[-<n>].jsonl` beside it (logged in `shadow-migration.log`);
the branch keeps the Journal it holds, or has none until one is started. A copy held open by another process stays
where it is (logged) and the next hook tries again; meanwhile, on a branch with no Journal, each record fails
(`journal.unreadable`, the warning once per session), and once the copy is set aside recording stays off until a
Journal is started. A branch checked out again from its remote brings its committed Journal back, and its copy still
restores the Events after the last commit. To stop recording on purpose, delete the Journal **and** its backup copy. A
copy left under a folder named in `legacy_shadow_dirs` moves to the configured folder once.

### After a branch landed

The Events after a branch's last commit stay behind when it lands: a changed Journal file in the worktree, and the backup
copy. Once the worktree has left the branch (`git switch --detach` keeps the changed file), this sets both
aside:

    python <module>/cli.py [--worktree <path>] set-aside --branch <name> --head <sha>

- `--head` is the full SHA of the branch's reviewed commit and must be its tip. When that commit holds a Journal, the
  default branch (`origin`'s copy of it, so `git fetch --prune` first) must hold every Event of it, or the commit itself.
  When it holds none, there is nothing to compare, and the leftovers are set aside.
- A branch that is already deleted needs no `--head`. When the default branch holds its Journal, what is left over must
  continue that Journal or be an earlier state of it. When it holds none, no remote may still have the branch: its next
  checkout takes the leftover Events back.
- So it refuses on evidence against the landing, not on missing evidence. An unlanded branch that no worktree has checked
  out and that never committed its Journal is set aside too when you name it by mistake; its Events are in the copy.
- Only the Journal is looked at. That the branch's code landed is not checked: decide it before you delete the branch.
- With nothing left over it succeeds, `kept` is empty and `proof` is null, whether the branch landed or not. `note` then
  says so when no branch here and no landed Journal has that name: check the spelling.
- Refused, with nothing changed: `journal.not_landed`, `journal.branch_in_use` (a worktree has the branch checked out),
  `journal.other_branch` (`a/b` and `a__b` share a file name, and the leftover is the other one's), `journal.usage` (exit 2:
  a wrong name, spelling or SHA), `journal.recording_off` (exit 3: no Journal folder is known here; a machine that only
  does not record sets aside all the same).
- A worktree in the middle of a rebase or bisect of the branch does not count as having it checked out: end that first.
- The leftovers are first copied to `<git common dir>/<[journal] shadow_dir>/kept/<branch>.<local time>[-<n>].jsonl` and
  read back. Then the file goes back to what the worktree's commit holds (a file that commit does not hold is deleted), and the
  backup copy is deleted, one under `legacy_shadow_dirs` too. The answer names each copy with its SHA-256. The guard does
  not protect `kept/`: move or delete the copies as you like.
- When a step fails (exit 4), nothing without a copy is gone, and `details.kept` names the copies already made, if any:
  run the command again.
- It works on one worktree and the backup copy. A changed file in another worktree needs a call there.

## Configuration

The settings are the `[journal]` tables of `deskcheck.toml` (the project) and `deskcheck.local.toml`
(the machine's `%ProgramData%\Deskcheck\` file, then the project root's). The machine file counts only when
it and its folder are no link and are owned by Administrators, SYSTEM or the account that runs, the owners the
runner asks for too; any other file, also one whose owner cannot be read, counts as none, its `record` too, and
nothing says so. While another process has that folder open for a rename, the last good settings stay. A project uses the Journal by
having a `[journal]` table, which may be empty. A checkout with no `deskcheck.toml` (one the Runner does
not test, such as the Deskcheck repository itself) puts that table in `.deskcheck/journal.toml` at its
root: the Journal alone reads it, in `deskcheck.toml`'s place and by the same rules (`record` in it is
dropped), and ignores it wherever a `deskcheck.toml` exists. Keys:

| Key | Default | Meaning |
|---|---|---|
| `dir` | `.deskcheck/journal` | Folder of the Journals, relative to the project root. |
| `record` | `false` | **Local files only.** Recording is on for this machine; without it the hooks do nothing at all. A project cannot switch it on for everyone who checks it out: a project-root `deskcheck.local.toml` that the repository tracks is the repository's, so its `record` is ignored and the machine's file decides (its other keys still count). The hooks read the repository's index file for that, not git, so every session gets one answer: tracked when the index holds an entry of that name, case ignored. An index they cannot read (a split or sparse index, say) leaves it unknown where the file's `record` and the machine file's differ: nothing records there, the guard still guards, `status` says `record_unknown` and the session start says why; where they agree, that answer holds. A machine file that has to decide and names a `record` that cannot be read (a typo in the file, with no good settings before it) leaves it unknown in the same way, and the session start names that file. `deskcheck config --resolved` shows the file's `record` as written; the hooks apply the rule. |
| `default_branch` | `origin/HEAD`, else `main`, else `master` | The protected branch: no Journal there. |
| `branch_sample` | `x-1-y` | An example branch name of the project's scheme, for messages and the guard's file-name matching. |
| `shadow_dir` | `deskcheck-journal` | Folder name inside the git common directory for the backup copies. |
| `legacy_shadow_dirs` | none | Backup folder names an earlier configuration used. |
| `regression_suite` | `enrolled` | The GUI suite whose runs count as regression runs. |
| `main_app` | none | The project the final build is taken from. |
| `gate_log` | none | The gate's own run log, read by the report ("The gate's run log"): a file inside the project or below `%LOCALAPPDATA%/`. |
| `skill_map` | the module's neutral map | A JSON file mapping skills to roles. |
| `ownership_doc` | none | A document that explains who may start a Journal; the session-start hint names it. |
| `auto_start` | `false` | `true`: the hooks start the branch's Journal themselves (above). |
| `auto_start_skip` | none | Branch name prefixes of branches that keep no Journal, `auto_start` or not (land lines: `["land/"]`). |
| `[journal.facts] build`, `unit_test` | built-in words | Words that make a shell command a build or a unit-test run; they add to the built-ins. |
| `[journal.summary] patterns` | none | Extra regular expressions a summary is refused for. |

The full table, the cache, the runner fallback and the environment variables (`DESKCHECK_JOURNAL_RUNNER`,
`DESKCHECK_JOURNAL_STATE_DIR`) are described in the Deskcheck configuration document. Hooks read a
cached copy of the resolved settings from the state folder and never start the runner on an ordinary
call. The state folder is `DESKCHECK_JOURNAL_STATE_DIR`, else `deskcheck-journal` in the temp folder (`TEMP`, `TMP`;
`TMPDIR` first off Windows); one that is a link or a junction, or one another user owns, is never used (on
POSIX the user's own one is made mode 0700 when the group or others had access; on Windows one that Administrators own
counts as the user's; one that the hooks make is given to SYSTEM, Administrators and the user alone, and one whose
access list lets others in, or that this session may not list or write, is never used), and `deskcheck-journal-state` in the user's cache folder (`%LOCALAPPDATA%`, else
`$XDG_CACHE_HOME` or `~/.cache`) holds the state instead. The folder there goes through the same check; when it fails it too, no state is kept, the session's start
says so, and the Journal still records. When Windows does not tell who the user is, neither folder is made or used, only
the one `DESKCHECK_JOURNAL_STATE_DIR` names. A failure marker or a pending warning read back from it counts only as one of the helper's
error codes.

## Blind spots

- A build in an IDE is invisible: record it with `build --outside-agent true`; the build attempts then
  read UNKNOWN.
- Hand edits and other sessions' edits are not detected.
- Some git commands with a file pattern pass the guard: `git clean -f -- '*.jsonl'` while git does not track the
  Journal yet, and a rollback by some patterns with a bracket and no `:(glob)`, such as
  `git checkout -- '*/[^x]*.jsonl'`. The backstop restores the Journal after either, with a `gap`; when its backup
  copy is gone too, the uncommitted lines are lost. Name the files instead of a pattern.
- A run record a shell command writes into `.deskcheck/runs` is imported like the fleet's: the guard refuses only
  the file tools on it, and a run record carries no proof of the gate that wrote it.
- An Event appended outside the helper in the right form (the next id, a valid Event) is kept like one the helper
  wrote. The Journal is an honest record with loss recovery; it does not prove who wrote a line. Proof of authorship
  needs a check the agent cannot write.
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
