#!/usr/bin/env python
"""The Journal helper: the only writer of a branch's Journal.

A Journal is <[journal] dir>/<branch>.jsonl (the folder, the shadow folder and the state folder come
from journal_config) - one JSON Event per line, UTF-8 without BOM, LF, append-only. The helper validates every Event,
assigns its id and time under an exclusive lock and appends it; nobody else writes the file. Recording happens only
where this machine records the checkout's Journal - `[journal] record`, a key of the local files only
- AND the current branch's Journal exists; `start` is the only command that creates one, never on the
default branch (`[journal] default_branch`).

Contract: journal/README.md. Stdlib only, Python 3.11.

    python <module>/cli.py [--worktree <path>] <command> [options]
    commands: start, record <type>, gap, status, import-runs

`import-runs` reads the GUI fleet's run records (<worktree>/.deskcheck/runs/*.json,
deskcheck.fleet-run/1) and appends the gui-test-start / gui-test Events the Journal does not hold
yet; the hooks call it through import_runs_if_changed().

Exit codes: 0 done, 1 internal error, 2 invalid Event (nothing appended), 3 recording off,
4 recording failed (failure marker set: warn once, keep working), 5 start refused.
Every refusal writes one JSON line to stderr: {"code", "message", "details"}.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
import zlib
from datetime import datetime
from pathlib import Path

from . import config as journal_config  # stdlib only
# The summaries go to the shared repository: every free text is checked against the module's own
# machine-path and credential patterns and the project's `[journal.summary] patterns`.
from . import summary as journal_summary  # stdlib only; it compiles the patterns when a text is first checked

SUMMARY_LIMIT = 200

EXIT = {
    "journal.unknown_type": 2, "journal.missing_field": 2, "journal.invalid_value": 2,
    "journal.field_not_allowed": 2, "journal.summary_too_long": 2,
    "journal.summary_rejected": 2, "journal.unknown_target": 2, "journal.duplicate_result": 2,
    "journal.recording_off": 3,
    "journal.lock_timeout": 4, "journal.unreadable": 4, "journal.write_failed": 4,
    "journal.already_started": 5, "journal.no_branch": 5, "journal.master_branch": 5,
    "journal.usage": 2, "journal.internal": 1,
}


class TelemetryError(Exception):
    def __init__(self, code, message, details=None):
        super().__init__(message)
        self.code, self.message, self.details = code, message, details or {}

    def to_json(self):
        return {"code": self.code, "message": self.message, "details": self.details}

    def envelope(self):
        return json.dumps(self.to_json(), ensure_ascii=False)


def exit_code_for(code):
    return EXIT.get(code, 1)


# -- Event types ------------------------------------------------------------------
VERDICTS = ["PASS", "FAIL", "UNKNOWN", "NOT RUN"]
FAILURE_KINDS = ["none", "product", "infrastructure", "refused", "unobserved"]
PAIRING = {"PASS": ["none"], "FAIL": ["product"], "UNKNOWN": ["infrastructure", "unobserved"],
           "NOT RUN": ["refused", "unobserved"]}
SEVERITIES = ["critical", "major", "minor"]
# The Human-intervention kinds: a project's guide may give each its examples (the decision table);
# a new kind is added there and here together.
KINDS = ["requirement-clarification", "implementation-guidance", "diagnosis-help",
         "defect-report", "environment-fix", "developer-review", "decision"]
# A skill's role: the skill map (skills: [journal] skill_map, else the neutral map) maps each
# skill to one; "unmapped" is a skill the map does not know (new, or renamed by a plugin update). A new role is added
# here and there.
ROLES = ["review", "tdd", "debugging", "plan", "implement", "verification", "gui-gate", "journal",
         "report", "other", "unmapped"]
# A host GUI action or protected write of the host rule (deskcheck_hostrule.classify): a host-exception's `action`.
HOST_ACTIONS = ["run", "record", "catalogue", "check", "locate", "conformance", "app-start", "uia-dump", "readiness-record",
                "plugin-enablement"]
FULL_HASH = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")
# A fleet run id (deskcheck.fleet-run/1 `run_id`, e.g. 20261002T120447038Z-98ad7207): it names a
# file, so letters, digits, `.`, `_`, `-` only.
RUN_ID = re.compile(r"[0-9A-Za-z][0-9A-Za-z._-]{0,99}")

# field -> kind. "text" is free text (single line, <= 200 chars, the summary check).
FIELD_KIND = {
    "branch": "text", "commit": "hash", "schema": "int", "reason": "text", "kind": "kind",
    "message": "ref", "from": "ref", "verdict": "verdict",
    "evidence": "text", "outside_agent": "bool", "suite": "text", "queued_at": "time",
    "failure_kind": "failure_kind", "exit_code": "int", "start": "ref", "skill": "text", "role": "role",
    "subagent": "text", "file": "text", "independent": "bool", "reviewer": "text",
    "severity": "severity", "finding": "ref", "human_review_required": "bool", "what": "what",
    "where": "text", "run": "run", "started_at": "time", "finished_at": "time", "action": "action",
}
# The type a reference must point at (None = any Event).
REF_TYPE = {"from": None, "message": "developer-message",
            "finding": "review-finding", "start": "gui-test-start"}

R, O, NO = "R", "O", "-"
# type -> (summary rule, required fields, optional fields)
TYPES = {
    "feature-start": (O, ["branch", "commit", "schema"], []),
    "late-start": (O, ["reason"], []),
    "iteration": (R, [], []),
    "self-fix": (R, [], []),
    "human-intervention": (R, ["kind"], ["message"]),
    "gap": (O, ["from", "reason"], []),
    "build": (O, ["verdict", "evidence"], ["outside_agent"]),
    "unit-test": (O, ["verdict", "evidence"], []),
    # `run`: the fleet's run id, the dedupe key of an imported run; the fleet's own times
    # travel in started_at / finished_at, ts stays the helper's clock.
    "gui-test-start": (O, ["suite", "queued_at"], ["run", "started_at"]),
    "gui-test": (O, ["suite", "verdict", "failure_kind", "evidence"],
                 ["exit_code", "start", "run", "finished_at"]),
    "commit": (O, ["commit"], []),
    "skill-start": (O, ["skill"], ["role"]),
    "subagent-start": (O, ["subagent"], []),
    "subagent-stop": (O, ["subagent"], []),
    "file-edit": (O, ["file"], []),
    "review-start": (R, ["independent", "reviewer"], []),
    "review-finding": (R, ["severity"], []),
    "review-fix": (R, ["finding"], []),
    "review-iteration": (R, [], []),
    "review-complete": (R, ["verdict", "human_review_required"], []),
    "not-applicable": (R, ["what"], []),
    "knowledge-captured": (R, ["where"], []),
    # A host GUI action the test author allowed in the host rule's prompt; ts is "when".
    "host-exception": (R, ["action"], []),
    "developer-message": (NO, [], []),
    "turn-end": (NO, [], []),
}
ENUMS = {"kind": KINDS, "verdict": VERDICTS, "failure_kind": FAILURE_KINDS, "severity": SEVERITIES,
         "what": ["gui-acceptance"], "role": ROLES, "action": HOST_ACTIONS}
# The gate's exit code -> (verdict, failure_kind); any other code -> UNKNOWN/infra. The gate does not
# record itself: import-runs reads the code from its run record.
EXIT_CODE_VERDICT = {0: ("PASS", "none"), 1: ("FAIL", "product"),
                     70: ("UNKNOWN", "infrastructure"), 71: ("NOT RUN", "refused")}


# Who may record a verdict Event - a GUI verdict arrives through the gate's run record
# (import-runs records it as gui-runner), a build or test run through the facts hook. The
# Developer's IDE build (`build --outside-agent true`) is the one an agent records by hand.
VERDICT_OWNER = {"gui-test-start": "gui-runner", "gui-test": "gui-runner",
                 "build": "hook:telemetry_facts", "unit-test": "hook:telemetry_facts",
                 "host-exception": "hook:hostrule"}


def owned(event):
    """True unless the Event is a verdict recorded by someone other than its owner."""
    owner = VERDICT_OWNER.get(event.get("type"))
    return owner is None or event.get("agent") == owner or \
        (event.get("type") == "build" and event.get("outside_agent") is True)


def verdict_for_exit_code(code):
    return EXIT_CODE_VERDICT.get(code, ("UNKNOWN", "infrastructure"))


def _check_text(field, value, type_, extra=()):
    """`value` as a free-text field may hold it: text, one line of at most SUMMARY_LIMIT characters, no hit of the
    module's own summary patterns or of `extra` (the project's [journal.summary] patterns)."""
    if not isinstance(value, str):
        raise TelemetryError("journal.invalid_value", "%s must be text" % field,
                             {"field": field, "value": value, "allowed": "text"})
    # Every break str.splitlines() knows (U+2028, U+0085, ...), not only \n and \r: one of them
    # written raw would split the Event in two for any reader that uses splitlines().
    if (value and value.splitlines() != [value]) or len(value) > SUMMARY_LIMIT:
        raise TelemetryError("journal.summary_too_long",
                             "%s must be one line of at most %d characters" % (field, SUMMARY_LIMIT),
                             {"field": field, "limit": SUMMARY_LIMIT, "length": len(value)})
    name = journal_summary.first_hit(value, extra)
    if name:
        # Name the pattern only: echoing the match would leak what the check exists to stop.
        raise TelemetryError("journal.summary_rejected",
                             "%s of %s holds a %s; summarise without it" % (field, type_, name),
                             {"field": field, "pattern": name})


def _invalid(field, value, allowed, why=None):
    return TelemetryError("journal.invalid_value", why or "%s: %r is not allowed" % (field, value),
                          {"field": field, "value": value, "allowed": allowed})


def _coerce(field, value, type_, extra=()):
    kind = FIELD_KIND[field]
    if kind == "text":
        _check_text(field, value, type_, extra)
        if not value:
            raise TelemetryError("journal.missing_field", "%s needs --%s" % (type_, _flag(field)),
                                 {"field": field, "type": type_, "required": _required(type_)})
        return value
    if kind in ("int", "ref"):
        if isinstance(value, bool):
            raise _invalid(field, value, "integer")
        if isinstance(value, str):
            if not re.fullmatch(r"-?\d+", value.strip()):
                raise _invalid(field, value, "integer")
            value = int(value)
        if not isinstance(value, int) or (kind == "ref" and value < 1):
            raise _invalid(field, value, "integer" if kind == "int" else "Event id >= 1")
        return value
    if kind == "bool":
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in ("true", "false"):
            return text == "true"
        raise _invalid(field, value, ["true", "false"])
    if kind == "hash":
        if not isinstance(value, str) or not FULL_HASH.match(value):
            raise _invalid(field, value, "full commit hash (40 hex)")
        return value
    if kind == "time":
        try:
            parsed = datetime.fromisoformat(str(value))
        except ValueError:
            raise _invalid(field, value, "ISO-8601 time with offset") from None
        if parsed.tzinfo is None:  # the report compares it with ts, which has one
            raise _invalid(field, value, "ISO-8601 time with offset",
                           "%s: %r has no time-zone offset" % (field, value))
        return str(value)
    if kind == "run":
        if not isinstance(value, str) or not RUN_ID.fullmatch(value):
            raise _invalid(field, value, "run id (letters, digits, . _ -; at most 100)")
        return value
    allowed = ENUMS[kind]
    if value not in allowed:
        raise _invalid(field, value, allowed)
    return value


def _flag(field):
    return field.replace("_", "-")


def _required(type_):
    rule, required, _ = TYPES[type_]
    return sorted(required + (["summary"] if rule == R else []))


def _allowed_fields(type_):
    rule, required, optional = TYPES[type_]
    return sorted(required + optional + ([] if rule == NO else ["summary"]))


def validate(type_, agent, summary=None, events=None, **fields):
    """The Event as it will be written, minus id and ts; raises TelemetryError (exit 2).
    `events` (id -> type) enables the reference checks; without it they are skipped. Its texts are checked against the
    module's own summary patterns; the helper's own calls add the project's (_validate)."""
    return _validate(type_, agent, summary, events, fields)


def summary_patterns(config):
    """The project's `[journal.summary] patterns` from its settings (journal_config), () without any."""
    return tuple(config["summary"]["patterns"]) if config else ()


def _validate(type_, agent, summary, events, fields, extra=()):
    """validate() with `extra`, the project's summary patterns (summary_patterns). `fields` is a dict, never keywords:
    a field the CLI passes can never become a parameter of this function."""
    if type_ not in TYPES:
        raise TelemetryError("journal.unknown_type", "unknown Event type '%s'" % type_,
                             {"allowed": list(TYPES)})
    rule, required, optional = TYPES[type_]
    fields = {k: v for k, v in fields.items() if v is not None}
    for field in fields:
        if field not in required and field not in optional:
            raise TelemetryError("journal.field_not_allowed",
                                 "%s does not take --%s" % (type_, _flag(field)),
                                 {"field": field, "type": type_,
                                  "allowed_fields": _allowed_fields(type_)})
    if not agent or not isinstance(agent, str):
        raise TelemetryError("journal.missing_field", "every Event needs --agent",
                             {"field": "agent", "type": type_, "required": ["agent"]})
    _check_text("agent", agent, type_, extra)
    if summary == "":
        summary = None
    if summary is not None and rule == NO:
        raise TelemetryError("journal.field_not_allowed", "%s carries a time only" % type_,
                             {"field": "summary", "type": type_,
                              "allowed_fields": _allowed_fields(type_)})
    if type_ == "gui-test" and "exit_code" in fields and "verdict" not in fields:
        code = _coerce("exit_code", fields["exit_code"], type_, extra)
        fields["verdict"], derived_kind = verdict_for_exit_code(code)
        fields.setdefault("failure_kind", derived_kind)
    for field in required:
        if field not in fields:
            raise TelemetryError("journal.missing_field", "%s needs --%s" % (type_, _flag(field)),
                                 {"field": field, "type": type_, "required": _required(type_)})
    if rule == R and summary is None:
        raise TelemetryError("journal.missing_field", "%s needs --summary" % type_,
                             {"field": "summary", "type": type_, "required": _required(type_)})
    if summary is not None:
        _check_text("summary", summary, type_, extra)
    event = {"type": type_, "agent": agent}
    if summary is not None:
        event["summary"] = summary
    for field in required + optional:
        if field in fields:
            event[field] = _coerce(field, fields[field], type_, extra)
    if not owned(event):
        raise _invalid("agent", agent, [VERDICT_OWNER[type_]],
                       "%s is recorded by %s only%s" % (
                           type_, VERDICT_OWNER[type_],
                           "; the Developer's own build: --outside-agent true"
                           if type_ == "build" else ""))
    if type_ == "gui-test" and "exit_code" in event and \
            verdict_for_exit_code(event["exit_code"])[0] != event["verdict"]:
        raise _invalid("verdict", event["verdict"], [verdict_for_exit_code(event["exit_code"])[0]],
                       "exit code %d means %s, not %s" % (
                           event["exit_code"], verdict_for_exit_code(event["exit_code"])[0],
                           event["verdict"]))
    if type_ == "gui-test":
        good = PAIRING[event["verdict"]]
        if event["failure_kind"] not in good:
            raise _invalid("failure_kind", event["failure_kind"], good,
                           "a %s gui-test takes failure kind %s" % (event["verdict"],
                                                                    " or ".join(good)))
    if events is not None:
        for field, want in REF_TYPE.items():
            if field in event:
                got = events.get(event[field])
                if got is None or (want is not None and got != want):
                    raise TelemetryError("journal.unknown_target",
                                         "--%s %s names no %s Event" % (_flag(field), event[field],
                                                                        want or "existing"),
                                         {"field": field, "id": event[field]})
    return event


# -- branch and Journal path --------------------------------------------------
def _git(worktree, *args):
    try:
        proc = subprocess.run(["git", "-C", str(worktree or os.getcwd())] + list(args),
                              capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", "replace")


# A hook is one short process that asked git the same question three times per Event (~40 ms a
# spawn on Windows, and hooks must stay cheap). remember_branch() turns on a per-process memo; the
# CLI and in-process callers leave it off, so a branch switch between calls is always seen.
_BRANCH_MEMO = None
_SETTINGS_MEMO = {}  # the same switch: one process, one [journal] config per checkout
_DEFAULT_MEMO = {}  # and one default branch per checkout


def remember_branch():
    global _BRANCH_MEMO
    _BRANCH_MEMO = {}
    _SETTINGS_MEMO.clear()
    _DEFAULT_MEMO.clear()
    journal_config.remember()  # and each checkout's config cache read once


def forget_branch():
    """Back to no memo (the CLI's way; a test that turned remember_branch() on)."""
    global _BRANCH_MEMO
    _BRANCH_MEMO = None
    _SETTINGS_MEMO.clear()
    _DEFAULT_MEMO.clear()
    journal_config.forget()


def settings(root):
    """The Journal's settings for the checkout `root` (journal_config.load: the cached [journal] config, rebuilt when a
    toml or the runner changed). Read once per hook process (remember_branch), every time otherwise."""
    key = os.path.normcase(str(root))
    if _BRANCH_MEMO is not None and key in _SETTINGS_MEMO:
        return _SETTINGS_MEMO[key]
    config = journal_config.load(root)
    if _BRANCH_MEMO is not None:
        _SETTINGS_MEMO[key] = config
    return config


def journal_dir(root):
    """The Journal folder of the checkout `root`, as its names (`[journal] dir`: docs/journal -> docs, journal); None
    when its config could not be resolved and no good one came before (then there is no Journal)."""
    return journal_config.journal_parts(settings(root))


def branch_and_root(worktree=None):
    """(branch, top level) of the working tree; branch None on detached HEAD or outside git."""
    key = str(worktree or os.getcwd())
    if _BRANCH_MEMO is not None and key in _BRANCH_MEMO:
        return _BRANCH_MEMO[key]
    result = _branch_and_root(worktree)
    if _BRANCH_MEMO is not None:
        _BRANCH_MEMO[key] = result
    return result


_UNSETTLED = object()
_HEAD_REF = "ref: refs/heads/"


def _disk_branch_and_root(worktree):
    """(branch, root) from `.git` and HEAD alone (a git spawn is the tail of the hook
    latency); _UNSETTLED where only git can tell (GIT_DIR, inside a git dir, odd files)."""
    if any(os.environ.get(k) for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_CEILING_DIRECTORIES")):
        return _UNSETTLED
    folder = os.path.abspath(str(worktree or os.getcwd()))
    while True:
        if os.path.basename(folder).lower() == ".git":
            return _UNSETTLED
        dot = os.path.join(folder, ".git")
        if os.path.exists(dot):
            break
        parent = os.path.dirname(folder)
        if parent == folder:
            return _UNSETTLED
        folder = parent
    try:
        if os.path.isfile(dot):  # a linked worktree or submodule: `gitdir: <path>`
            with open(dot, encoding="utf-8") as fh:
                line = fh.read().strip()
            if not line.startswith("gitdir:"):
                return _UNSETTLED
            dot = os.path.join(folder, line[len("gitdir:"):].strip())
        with open(os.path.join(dot, "HEAD"), encoding="utf-8") as fh:
            head = fh.read().strip()
    except (OSError, UnicodeDecodeError):
        return _UNSETTLED
    root = folder.replace("\\", "/")
    if head.startswith(_HEAD_REF) and len(head) > len(_HEAD_REF):
        return head[len(_HEAD_REF):], root
    if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", head):
        return None, root
    return _UNSETTLED


def _branch_and_root(worktree):
    disk = _disk_branch_and_root(worktree)
    if disk is not _UNSETTLED:
        return disk
    out = _git(worktree, "rev-parse", "--show-toplevel", "--abbrev-ref", "HEAD")
    if not out:
        return None, None
    lines = out.splitlines()
    if len(lines) < 2:
        return None, None
    root, branch = lines[0].strip(), lines[1].strip()
    if not branch or branch == "HEAD":
        return None, root
    return branch, root


def file_name(branch):
    return branch.replace("/", "__")


def journal_path(worktree=None):
    branch, root = branch_and_root(worktree)
    folder = journal_dir(root) if branch else None
    if folder is None:
        return None
    return Path(root, *folder, file_name(branch) + ".jsonl")


def record_enabled(worktree=None):
    """`[journal] record` of the checkout of `worktree` is true: this machine records its Journal.
    A key of the local files only, so a machine without it records nothing.
    The hooks ask it first; in a hook process it reads the config once. Never raises."""
    try:
        root = branch_and_root(worktree)[1]
        return bool(root) and settings(root)["record"] is True
    except Exception:
        return False


def recording_on(worktree=None):
    """This machine records here (`[journal] record`) and there is a Journal - or its shadow, from which the next
    write restores it."""
    try:
        journal = Journal(worktree)
        return bool(journal.branch) and journal.record_enabled() and journal.present()
    except Exception:
        return False


# -- the default branch: it never has a Journal ----------------------------------------------
_ORIGIN = "refs/remotes/origin/"


def default_branch(root):
    """`[journal] default_branch`, else origin/HEAD's branch, else `main` when a branch of that name exists, else
    `master`. Resolved only where a branch is compared with it - start, SessionStart and, with `[journal]
    auto_start`, a file edit or commit on a branch without a Journal (the default branch's own, each time) - from the
    files under the git common dir (no git process but in a reftable repository), once per hook process."""
    key = os.path.normcase(str(root))
    if _BRANCH_MEMO is not None and key in _DEFAULT_MEMO:
        return _DEFAULT_MEMO[key]
    name = settings(root)["default_branch"] or _find_default_branch(root)
    if _BRANCH_MEMO is not None:
        _DEFAULT_MEMO[key] = name
    return name


def is_default_branch(root, branch):
    """`branch` is the checkout's default branch (case-insensitive, as git on Windows)."""
    return bool(branch) and bool(root) and branch.lower() == default_branch(root).lower()


def _find_default_branch(root):
    """The default branch when `[journal] default_branch` is unset: origin/HEAD's branch, else main when a local or
    origin branch `main` exists (a loose ref or packed-refs), else master. A reftable repository has no ref files: git
    answers there."""
    try:
        common = git_common_dir(root)
    except OSError:
        common = None
    if common is None:
        return "master"
    common = Path(common)
    if (common / "reftable").is_dir():
        head = (_git(root, "symbolic-ref", "-q", "refs/remotes/origin/HEAD") or "").strip()
        if head.startswith(_ORIGIN) and len(head) > len(_ORIGIN):
            return head[len(_ORIGIN):]
        if any(_git(root, "rev-parse", "-q", "--verify", ref) for ref in ("refs/heads/main", _ORIGIN + "main")):
            return "main"
        return "master"
    try:
        head = (common / "refs" / "remotes" / "origin" / "HEAD").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        head = ""
    if head.startswith("ref: " + _ORIGIN) and len(head) > len("ref: " + _ORIGIN):
        return head[len("ref: " + _ORIGIN):]
    if any(_ref_exists(common, ref) for ref in ("refs/heads/main", _ORIGIN + "main")):
        return "main"
    return "master"


def _ref_exists(common, ref):
    if (common / ref).is_file():
        return True
    try:
        with open(common / "packed-refs", encoding="utf-8", errors="replace") as fh:
            return any(line.rstrip("\r\n").endswith(" " + ref) for line in fh if not line.startswith(("#", "^")))
    except OSError:
        return False


# -- the backstop: a shadow copy outside the worktree -------------------------------------
# No guard reading shell text can fail closed, so every write also copies the
# Journal to <git common dir>/<[journal] shadow_dir>/<name>.jsonl (default deskcheck-journal), and
# backstop() restores the Journal from it when it is missing, shorter or changed. Deleting the
# Journal on purpose means deleting its shadow too. A copy left under a legacy shadow folder name
# (`[journal] legacy_shadow_dirs`) moves to the configured folder once.
SHADOW_LOG = "shadow-migration.log"
# Journal path -> (size, mtime) of Journal and shadow when repair() last found them equal: a hook
# repairs twice (backstop, then record), and the second full read is half its file time.
_CLEAN = {}


def git_common_dir(root):
    """The git dir all worktrees of `root` share, read from the files (no git process)."""
    dot = Path(root, ".git")
    if dot.is_dir():
        return dot
    text = dot.read_text(encoding="utf-8", errors="replace").strip()
    if not text.startswith("gitdir:"):
        return None
    gitdir = Path(text[len("gitdir:"):].strip())
    if not gitdir.is_absolute():
        gitdir = Path(root, gitdir)
    try:
        common = (gitdir / "commondir").read_text(encoding="utf-8").strip()
    except OSError:
        return gitdir
    common = Path(common)
    return common if common.is_absolute() else (gitdir / common).resolve()


# -- the write path ----------------------------------------------------------------
LOCK_WAIT = 2.0
# A writer in a loop re-takes the lock within microseconds and starves the 10 ms pollers. After
# RELOCK_BURST quick re-takes (a hook needs 2-3: backstop, record) it waits RELOCK_GAP first.
RELOCK_GAP = 0.05  # > the 10 ms poll even at Windows 15.6 ms timer ticks under load
RELOCK_BURST = 3
_LAST_RELEASE = None
_RELOCKS = 0
HELPER_AGENT = "telemetry"  # the agent of a gap the helper appends itself
RECORD_TYPES = [t for t in TYPES if t not in ("feature-start", "late-start")]


def state_dir():
    """Where failure markers live: outside the repository - the Journal's one state folder
    (journal_config.state_dir: DESKCHECK_JOURNAL_STATE_DIR, else %TEMP%\\deskcheck-journal)."""
    return Path(journal_config.state_dir())


# The prefix the helper writes every line with (id, ts, type in this order): reading id and type
# from it is about 5 times faster than json.loads, and a hook reads the whole Journal.
PREFIX = re.compile(r'\{"id": (\d+), "ts": "[^"\\]*", "type": "([a-z-]+)"')


class Journal:
    """The current branch's Journal and its sidecars; branch None on detached HEAD/outside git.
    `unresolved`: the [journal] config could not be resolved and no good one came before it - no
    path and no shadow, so nothing is recorded, restored or started. `inert`: the
    checkout has not opted in (no [journal] table of its own) - the same, and nothing at all is
    written for it: its own hooks, or none, keep whatever it holds."""

    def __init__(self, worktree=None):
        self.branch, self.root = branch_and_root(worktree)
        self.path = self.rel = self.shadow = None  # detached HEAD: no shadow either
        self.legacy = ()
        self.unresolved = self.inert = False
        self.config = config = settings(self.root) if self.root else None
        if self.branch:
            name = file_name(self.branch)
            # keyed by the checkout too: one clone's failure is no gap in another
            where = hashlib.sha1(os.path.normcase(os.path.realpath(self.root))
                                 .encode("utf-8")).hexdigest()[:8]
            self.marker = state_dir() / ("%s-%s.failed" % (name, where))
            folder = journal_config.journal_parts(config)
            if folder is None:
                if config["paths_known"]:
                    self.inert = True
                else:
                    self.unresolved = True
                return
            self.rel = "/".join(folder + (name + ".jsonl",))
            self.path = Path(self.root, *folder, name + ".jsonl")
            self.lock_path = self.path.with_name(name + ".lock.local")
            try:
                common = git_common_dir(self.root)
            except OSError:
                common = None
            if common:
                self.shadow = common / config["shadow_dir"] / (name + ".jsonl")
                self.legacy = tuple(common / old / (name + ".jsonl")
                                    for old in config["legacy_shadow_dirs"]
                                    if old.lower() != config["shadow_dir"].lower())

    def record_enabled(self):
        """`[journal] record` of this checkout: this machine records its Journal."""
        return bool(self.config) and self.config["record"] is True

    def blocked_reason(self):
        """Why this machine records nothing here, whatever Journal the branch has, or None: `no_config` - the settings
        cannot be read and no good ones came before, said only where the local files ask to record, else
        `record_off`; `not_opted_in`; `record_off` - this machine does not record here."""
        if self.unresolved:
            return "no_config" if journal_config.wants_record(self.root) else "record_off"
        if self.inert:
            return "not_opted_in"
        return None if self.record_enabled() else "record_off"

    def off_reason(self):
        """Why nothing is recorded here, or None when it is: blocked_reason(), else `no_journal` without a Journal."""
        return self.blocked_reason() or (None if self.present() else "no_journal")

    def exists(self):
        return self.path is not None and self.path.is_file()

    def present(self):
        """The Journal or its shadow exists: recording is on - a shadow left under a legacy
        shadow folder name (`[journal] legacy_shadow_dirs`) too, which the next backstop moves."""
        return self.exists() or (self.shadow is not None and self.shadow.is_file()) or \
            any(old.is_file() for old in self.legacy)

    def migrate_shadow(self):
        """Under the lock: a shadow copy this branch left under a folder name of
        before (`[journal] legacy_shadow_dirs`) moves to the configured shadow folder when
        that holds none. When both exist, the
        old one is deleted only when it is a byte-prefix of the configured one (it holds no Event
        the new one lacks); otherwise both stay (a fresh Journal was seeded, or a move
        failed half-way - the old history survives). Either way one line goes to the state
        folder's shadow-migration.log, once per state of the old copy. Left behind for nothing, an
        old copy could bring a deleted Journal back on a re-created branch (a known limit). A
        failure here is no failure of the write: the next backstop tries again."""
        for old in self.legacy:
            try:
                if not old.is_file():
                    continue
                if not self.shadow.is_file():
                    self.shadow.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(old, self.shadow)
                    continue
                stat = old.stat()
                seen = state_dir() / ("shadow-kept-%08x.json" % zlib.crc32(
                    os.path.normcase(str(old)).encode("utf-8")))
                stamp = [stat.st_size, stat.st_mtime_ns]
                try:
                    if json.loads(seen.read_text(encoding="utf-8")) == stamp:
                        continue  # kept already, and unchanged since: no second read, no second line
                except (OSError, ValueError):
                    pass
                if self.shadow.read_bytes().startswith(old.read_bytes()):
                    old.unlink()
                    _log_shadow_migration(self, old, "deleted %s: %s holds all of it" % (old, self.shadow))
                else:
                    _log_shadow_migration(self, old, "kept %s: it holds Events %s has not" % (old, self.shadow))
                    seen.parent.mkdir(parents=True, exist_ok=True)
                    seen.write_text(json.dumps(stamp), encoding="utf-8")
            except OSError:
                pass

    def save_shadow(self, payload=None, old_size=None):
        """Keep the shadow equal to the Journal: append `payload` when the shadow ends where the
        Journal ended, else copy the whole Journal. A failure here never fails the write."""
        if self.shadow is None:
            return
        try:
            if payload is not None and self.shadow.is_file() \
                    and self.shadow.stat().st_size == old_size:
                with open(self.shadow, "ab") as fh:
                    fh.write(payload)
                return
            _replace(self.shadow, self.path.read_bytes())
        except OSError:
            pass

    def _events_from(self, data, first_id):
        """True when `data` is whole lines of JSON Events numbered first_id, first_id + 1, ..."""
        try:
            lines = data.decode("utf-8").split("\n")
            if lines.pop() != "":
                return False
            for offset, line in enumerate(lines):
                if int(json.loads(line)["id"]) != first_id + offset:
                    return False
        except (ValueError, KeyError, TypeError):
            return False
        return True

    def _trusted(self, saved):
        """A shadow is trusted only as a whole Journal of this branch."""
        if not saved or not self._events_from(saved, 1):
            return False
        first = json.loads(saved.split(b"\n", 1)[0])
        return first.get("type") == "feature-start" and first.get("branch") == self.branch

    def _born_after(self, saved):
        """True when git's reflog says this branch was created after the shadow's Journal started: the oldest entry
        is `branch: Created from ...` and is later than its feature-start. Asked only before a restore. No reflog,
        an oldest entry of another kind (expired, or a branch made another way), or a ts that cannot be read: False,
        the shadow is trusted as before."""
        try:
            started = datetime.fromisoformat(json.loads(saved.split(b"\n", 1)[0])["ts"]).timestamp()
        except (ValueError, KeyError, TypeError):
            return False
        out = _git(self.root, "reflog", "show", "--date=unix", "--format=%gd %gs", "refs/heads/" + self.branch)
        lines = (out or "").strip().splitlines()
        oldest = re.match(r".*@\{(\d+)\} (.*)$", lines[-1]) if lines else None
        return bool(oldest) and oldest.group(2).startswith("branch: Created from") and \
            int(oldest.group(1)) > started

    def _set_aside(self, why):
        """Rename the shadow to <name>.replaced-<time>[-<n>].jsonl beside it, never over another, and log why
        (shadow-migration.log); -> True when it was renamed. A shadow held open (Windows refuses its rename, its
        delete and a replace onto it alike) stays where it is and is tried again by the next hook: no copy is made,
        nothing is overwritten."""
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        names = (self.shadow.with_name("%s.replaced-%s%s.jsonl" % (self.shadow.stem, stamp, "-%d" % n if n else ""))
                 for n in range(100))
        target = next((t for t in names if not t.exists()), None)
        try:
            if target is None:
                raise OSError("no free name")
            # Under the Journal lock, so no other writer takes the name between the look and the rename (a rename
            # onto a taken name fails on Windows and replaces it elsewhere)
            os.rename(str(self.shadow), str(target))
        except OSError as exc:
            _log_shadow_migration(self, None, "backup copy could not be set aside (%s), tried again by the next "
                                  "hook: %s" % (getattr(exc, "strerror", None) or exc, why))
            return False
        _log_shadow_migration(self, None, "backup copy set aside as %s: %s" % (target.name, why))
        return True

    def repair(self):
        """Under the lock: restore the Journal from the shadow when it is missing, shorter, changed
        or grown by anything but the next Events; -> 'missing' | 'cut' | 'changed' | 'torn' |
        None. A Journal without a trusted shadow seeds it; one that grew by the next Events (a
        pull) is kept and the shadow follows."""
        if self.shadow is None:
            return None
        stamp = self._stamp()
        if stamp is not None and _CLEAN.get(str(self.path)) == stamp:
            return None
        why = self._repair()
        _CLEAN[str(self.path)] = None if why else self._stamp()
        return why

    def _stamp(self):
        try:
            return tuple((s.st_size, s.st_mtime_ns)
                         for s in (self.path.stat(), self.shadow.stat()))
        except OSError:
            return None

    def _repair(self):
        try:
            saved = self.shadow.read_bytes()
        except OSError:
            saved = None  # unreadable = no shadow
        try:
            data = self.path.read_bytes()
        except FileNotFoundError:
            data = None
        if saved is not None and not self._trusted(saved):
            saved = None  # junk, or another branch's Journal: the Journal wins
        if saved is None:
            if data is not None and data.endswith(b"\n"):
                self.save_shadow()
            return None
        if data is not None and data.startswith(saved):
            tail = data[len(saved):]
            if not tail:
                return None
            last = json.loads(saved.rstrip(b"\n").rsplit(b"\n", 1)[-1])["id"]
            if self._events_from(tail, int(last) + 1):
                self.save_shadow()
                return None
            why = "torn" if not tail.endswith(b"\n") else "changed"
        else:
            why = "missing" if data is None else "cut" if saved.startswith(data) else "changed"
        # A branch deleted and created again under this name is a new branch: the shadow is the old branch's Journal.
        # Asked only when this branch holds no Journal or one that began otherwise - a branch re-created from
        # its remote brings the same Journal back, whose shadow stays trusted. The old copy is set aside, so no hook
        # restores it again and nothing asks git again; the new Journal, if any, becomes the shadow.
        if (data is None or _first_line(data) != _first_line(saved)) and self._born_after(saved):
            if self._set_aside("its branch was created after it began (a branch re-created under its name)") and \
                    data is not None and data.endswith(b"\n"):
                self.save_shadow()
            return None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            _replace(self.path, saved)
        except OSError as exc:
            raise TelemetryError("journal.write_failed", "Journal %s: restore failed" % self.rel,
                                 {"path": self.rel, "os_error": exc.strerror or str(exc)}) from None
        return why

    def read(self):
        """(id -> type, last id, last ts) - raises journal.unreadable when the file cannot be read,
        its last line is not a JSON Event, or it does not end in a newline (cut mid-write)."""
        try:
            data = self.path.read_bytes()
        except OSError:
            raise self._unreadable("cannot be read") from None
        self.gui_results = set()  # the gui-test-start ids that already have a verdict
        # The Events parsed, in Journal order: the first (the run import's late-start check), every
        # gui-test-start and gui-test (the run import dedupes on them) and the last line.
        self.parsed = []
        if not data:
            return {}, 0, None
        if not data.endswith(b"\n"):
            raise self._unreadable("last line is cut")
        lines = data.decode("utf-8", "replace").split("\n")[:-1]  # a line ends at \n only
        events, last, parsed = {}, None, []
        for number, line in enumerate(lines):
            fast = PREFIX.match(line) if 0 < number < len(lines) - 1 else None
            if fast and fast.group(2) not in ("gui-test", "gui-test-start"):  # No JSON parse
                events[int(fast.group(1))] = fast.group(2)
                continue
            try:
                event = json.loads(line)
                events[int(event["id"])] = event.get("type")
                parsed.append(event)
                last = event
            except (ValueError, KeyError, TypeError):
                if number == len(lines) - 1:
                    raise self._unreadable("last line is not a JSON Event") from None
        # A verdict holds its start for good: the Journal keeps every Event as recorded (a
        # `correction` line from an older Journal is read and changes nothing).
        self.gui_results = {e["start"] for e in parsed
                            if e.get("type") == "gui-test" and e.get("start") is not None}
        self.parsed = parsed
        return events, int(last["id"]), last.get("ts")

    def _unreadable(self, why):
        return TelemetryError("journal.unreadable", "Journal %s: %s" % (self.rel, why),
                              {"path": self.rel})

    @contextlib.contextmanager
    def lock(self):
        global _LAST_RELEASE, _RELOCKS
        if _LAST_RELEASE is not None and time.monotonic() < _LAST_RELEASE + RELOCK_GAP:
            _RELOCKS += 1
            if _RELOCKS > RELOCK_BURST:
                time.sleep(max(0.0, _LAST_RELEASE + RELOCK_GAP - time.monotonic()))
        else:
            _RELOCKS = 0
        deadline, started = time.monotonic() + LOCK_WAIT, time.monotonic()
        self.path.parent.mkdir(parents=True, exist_ok=True)  # the folder may be gone
        fd = os.open(str(self.lock_path), os.O_RDWR | os.O_CREAT)
        try:
            while True:
                try:
                    _lock_fd(fd)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        waited = int((time.monotonic() - started) * 1000)
                        raise TelemetryError("journal.lock_timeout",
                                             "Journal lock not acquired in %.0f s" % LOCK_WAIT,
                                             {"waited_ms": waited}) from None
                    time.sleep(0.01)
            try:
                yield
            finally:
                _unlock_fd(fd)
                _LAST_RELEASE = time.monotonic()
        finally:
            os.close(fd)

    def append(self, events, create=False):
        payload = b"".join(json.dumps(e, ensure_ascii=False).encode("utf-8") + b"\n"
                           for e in events)
        flags = os.O_WRONLY | getattr(os, "O_BINARY", 0)
        flags |= (os.O_CREAT | os.O_EXCL) if create else os.O_APPEND  # never a second Journal
        try:
            old_size = None if create else self.path.stat().st_size
            fd = os.open(str(self.path), flags)
            try:
                os.write(fd, payload)
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError as exc:
            raise TelemetryError("journal.write_failed", "Journal %s: write failed" % self.rel,
                                 {"path": self.rel, "os_error": exc.strerror or str(exc)}) from None
        self.save_shadow(None if create else payload, old_size)

    def fail(self, err):
        """Remember an exit-4 failure: the next good record appends a gap for it."""
        try:
            self.marker.parent.mkdir(parents=True, exist_ok=True)
            if not self.marker.exists():
                self.marker.write_text(err.code, encoding="utf-8")
        except OSError:
            pass

    def pending_gap(self):
        try:
            return self.marker.read_text(encoding="utf-8").strip() or "journal.internal"
        except OSError:
            return None


def _replace(path, data):
    """Write `data` to `path` through a temp file beside it: a reader sees old or new, never half."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp.local")
    with open(temp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(temp, path)


if os.name == "nt":
    import msvcrt

    def _lock_fd(fd):
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)

    def _unlock_fd(fd):
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _lock_fd(fd):
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock_fd(fd):
        fcntl.flock(fd, fcntl.LOCK_UN)


def _now(after=None):
    now = datetime.now().astimezone().replace(microsecond=0)
    if after:  # ts never decreases, even when the clock steps back
        try:
            previous = datetime.fromisoformat(after)
            if previous > now:
                return after
        except (TypeError, ValueError):
            pass
    return now.isoformat()


def _recording_off(journal, reason):
    return TelemetryError("journal.recording_off",
                          "recording is off (%s)" % reason.replace("_", " "),
                          {"reason": reason, "branch": journal.branch})


def append_event(type_, agent, summary=None, worktree=None, **fields):
    """Validate, lock, add a pending gap, append with the next id and the current time.
    Returns {"id", "type", "ts"[, "gap_id"]}; raises TelemetryError."""
    if type_ in TYPES and type_ not in RECORD_TYPES:
        raise _invalid("type", type_, RECORD_TYPES, "%s is written by start only" % type_)
    journal = Journal(worktree)  # its settings hold the project's summary patterns; an invalid Event exits 2 first
    extra = summary_patterns(journal.config)
    event = _validate(type_, agent, summary, None, fields, extra)
    reason = journal.off_reason()
    if reason:
        raise _recording_off(journal, reason)
    try:
        with journal.lock():
            restored = _restore(journal, "a Journal write")
            events, last_id, last_ts = journal.read()
            _validate(type_, agent, summary, events, fields, extra)
            if type_ == "gui-test" and event.get("start") in journal.gui_results:
                # `start` is the dedupe key of a run's verdict
                raise TelemetryError("journal.duplicate_result",
                                     "gui-test-start %s already has a verdict" % event["start"],
                                     {"field": "start", "id": event["start"]})
            lines, result = [], {}
            reason = journal.pending_gap()
            if reason:
                last_id += 1
                gap = {"id": last_id, "ts": _now(last_ts), "type": "gap", "agent": HELPER_AGENT,
                       "from": last_id - 1, "reason": "recording failed: " + reason}
                lines.append(gap)
                result["gap_id"] = last_id
            ts = _now(last_ts)
            lines.append(dict({"id": last_id + 1, "ts": ts}, **event))
            journal.append(lines)
            if reason:
                try:
                    journal.marker.unlink()
                except OSError:
                    pass
    except TelemetryError as err:
        if exit_code_for(err.code) == 4:
            journal.fail(err)
        raise
    if restored and "gap_id" not in result:
        result["gap_id"] = restored
    return dict({"id": last_id + 1, "type": type_, "ts": ts}, **result)


def _first_line(data):
    """A Journal's first line, without a BOM or a CR: a checkout with CRLF line ends holds the same Journal."""
    line = data.split(b"\n", 1)[0].rstrip(b"\r")
    return line[3:] if line.startswith(b"\xef\xbb\xbf") else line


def _log_shadow_migration(journal, old, what):
    """One line in <state dir>/shadow-migration.log: what became of the old copy and why."""
    try:
        folder = state_dir()
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().astimezone().replace(microsecond=0).isoformat()
        with open(folder / SHADOW_LOG, "a", encoding="utf-8", newline="\n") as fh:
            fh.write("%s %s: %s\n" % (stamp, journal.branch, what))
    except Exception:
        return


def _restore(journal, cause):
    """Under the lock: repair the Journal from its shadow and append the gap that names the loss
    and its cause; -> the gap's id, or None when nothing was lost. A shadow left under a
    legacy shadow folder name moves first."""
    journal.migrate_shadow()
    why = journal.repair()
    if not why:
        return None
    _, last_id, last_ts = journal.read()
    gap = {"id": last_id + 1, "ts": _now(last_ts), "type": "gap", "agent": HELPER_AGENT,
           "from": last_id,
           "reason": "Journal %s after %s; restored from the shadow copy" % (why, cause)}
    journal.append([gap])
    return gap["id"]


def backstop(worktree=None, cause=None):
    """Restore a lost Journal: the hooks call it after every shell or file tool, at session
    start and on each Developer message. -> the gap id, or None. Raises TelemetryError."""
    journal = Journal(worktree)
    if not journal.branch or not journal.record_enabled() or journal.shadow is None:
        return None
    if not journal.present():
        return None  # no Journal: recording is off
    try:
        with journal.lock():
            return _restore(journal, cause or "a tool call")
    except TelemetryError as err:
        if exit_code_for(err.code) == 4:
            journal.fail(err)
        raise


def record(type_, agent, summary=None, worktree=None, **fields):
    """Module API for the hooks: the new Event's id."""
    return append_event(type_, agent, summary, worktree, **fields)["id"]


# -- the fleet's run records ----------------------------------------
# The GUI fleet writes <worktree>/.deskcheck/runs/<run-id>.json (deskcheck.fleet-run/1) and the
# Journal imports it: at most one gui-test-start (a leased run: started_at set) and one gui-test
# (state finished) per run, both with `run` = the record's run_id - the key that dedupes them
# against a run the gate recorded itself and against a second import. ts stays the import time;
# the fleet's times travel in queued_at / started_at / finished_at.
RUNS_DIR = (".deskcheck", "runs")
RUN_SCHEMA = "deskcheck.fleet-run/1"
RUN_STATES = ("queued", "started", "finished")
RUN_AGENT = "gui-runner"  # the gate's own agent: an imported run reads as one recorded directly


class RunRecordError(ValueError):
    """A record that cannot be imported; `retry` when it may be a record cut mid-replace."""

    def __init__(self, why, retry=False):
        super().__init__(why)
        self.retry = retry


def _aware_time(text):
    try:
        moment = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo else None


def parse_run_record(name, data):
    """The record in file `name` (bytes `data`) as a dict; raises RunRecordError."""
    try:
        rec = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        raise RunRecordError("not a whole JSON document", retry=True) from None
    if not isinstance(rec, dict) or rec.get("schema") != RUN_SCHEMA:
        raise RunRecordError("not a %s record" % RUN_SCHEMA)
    run, state = rec.get("run_id"), rec.get("state")
    if not isinstance(run, str) or not RUN_ID.fullmatch(run) or name != run + ".json":
        raise RunRecordError("run_id does not name the file")
    if state not in RUN_STATES:
        raise RunRecordError("state is not one of %s" % ", ".join(RUN_STATES))
    if not isinstance(rec.get("branch"), str):
        raise RunRecordError("branch missing")
    if not isinstance(rec.get("suite"), str) or not rec["suite"]:
        raise RunRecordError("suite missing")
    for key, needed in (("queued_at", True), ("started_at", state == "started"),
                        ("finished_at", state == "finished")):
        if rec.get(key) is None:
            if needed:
                raise RunRecordError("%s missing" % key)
        elif _aware_time(rec[key]) is None:
            raise RunRecordError("%s is not a time with an offset" % key)
    code = rec.get("exit_code")
    if state == "finished" and (not isinstance(code, int) or isinstance(code, bool)):
        raise RunRecordError("exit_code missing")
    for key in ("evidence", "vm"):
        if rec.get(key) is not None and not isinstance(rec[key], str):
            raise RunRecordError("%s is not text" % key)
    return rec


def read_run_records(root, names=None):
    """([record], {file name: RunRecordError}) for <root>/.deskcheck/runs/*.json, or only the
    files `names`. A missing folder is no records; never raises."""
    folder = os.path.join(str(root), *RUNS_DIR)
    if names is None:
        try:
            names = sorted(n for n in os.listdir(folder) if n.endswith(".json"))
        except OSError:
            return [], {}
    records, bad = [], {}
    for name in names:
        try:
            with open(os.path.join(folder, name), "rb") as fh:
                data = fh.read()
            records.append(parse_run_record(name, data))
        except OSError:  # gone or locked mid-replace (the fleet writes a temp file, then moves it)
            bad[name] = RunRecordError("cannot be read", retry=True)
        except RunRecordError as err:
            bad[name] = err
    return records, bad


# The suite is the gate's own argument text (`case <path>` included), not a summary anyone wrote,
# so a text the summary rules refuse must not cost the run its verdict: it is recorded under this
# name instead, and the record is imported like any other.
UNRECORDABLE_SUITE = "suite text not recordable"


def _run_suite(suite, extra=()):
    try:
        _check_text("suite", suite, "gui-test", extra)
    except TelemetryError:
        return UNRECORDABLE_SUITE
    return suite


def plan_runs(records, branch, events, extra=()):
    """What `records` add to a Journal holding `events` (dicts, Journal order):
    ([(type, fields, run, start)], {file name: RunRecordError}). `fields` are validated, their texts also against
    `extra` (the project's summary patterns, summary_patterns); `start` is an existing gui-test-start id, the run id
    of a start planned before it, or None. Skipped:
    a record of another branch or of none ("" = detached HEAD), a queued run, a run that
    ended before the Journal's first Event (late start: counts stay lower bounds), and every
    Event the Journal already holds for the run (by `run`)."""
    if not branch or not events:
        return [], {}
    first = _aware_time(events[0].get("ts"))
    starts, verdicts, closed = {}, set(), set()
    for e in events:
        if e.get("type") == "gui-test-start" and e.get("run"):
            starts.setdefault(e["run"], e["id"])
        elif e.get("type") == "gui-test":
            if e.get("run"):
                verdicts.add(e["run"])
            if e.get("start") is not None:
                closed.add(e["start"])
    plan, bad = [], {}
    for rec in sorted(records, key=lambda r: r["run_id"]):
        run = rec["run_id"]
        if rec.get("branch") != branch or rec.get("state") not in ("started", "finished"):
            continue
        last = _aware_time(rec.get("finished_at") or rec.get("started_at"))
        if first is not None and last is not None and last < first:
            continue
        mine, start = [], starts.get(run)
        try:
            if rec.get("started_at") and start is None:
                fields = {"suite": _run_suite(rec["suite"], extra), "queued_at": rec["queued_at"], "run": run,
                          "started_at": rec["started_at"]}
                _validate("gui-test-start", RUN_AGENT, None, None, fields, extra)
                mine.append(("gui-test-start", fields, run, None))
                start = run
            if rec["state"] == "finished" and run not in verdicts and start not in closed:
                # the direct path's texts when the fleet fetched no artifacts (in-try exits)
                evidence = rec.get("evidence") or (
                    "lease on %s; artifacts fetched after the run" % (rec.get("vm") or "a VM")
                    if rec.get("started_at") else "refused before lease")
                fields = {"suite": _run_suite(rec["suite"], extra), "exit_code": rec["exit_code"],
                          "evidence": evidence, "run": run, "finished_at": rec["finished_at"]}
                _validate("gui-test", RUN_AGENT, None, None, fields, extra)
                mine.append(("gui-test", fields, run, start))
        except TelemetryError as err:
            bad[run + ".json"] = RunRecordError("%s: %s" % (err.code, err.message))
            continue
        plan += mine
    return plan, bad


def import_runs(worktree=None, names=None):
    """`import-runs`: append under the lock what the run records add (plan_runs). ->
    {"imported": [ids], "runs": [run ids], "skipped": {file name: why}, "settled": [file names]}
    - `settled` are the records read for good (imported or skipped); a record that may be cut
    mid-replace is not settled and is read again next time. Raises TelemetryError: exit 3 when
    recording is off. Sets no failure marker: nothing is lost, the next import retries."""
    journal = Journal(worktree)
    reason = journal.off_reason()
    if reason:
        raise _recording_off(journal, reason)
    records, bad = read_run_records(journal.root, names)
    result = {"imported": [], "runs": [], "skipped": {}, "settled": []}
    if any(r["branch"] == journal.branch and r["state"] != "queued" for r in records):
        with journal.lock():
            _restore(journal, "a run import")
            _, last_id, last_ts = journal.read()
            extra = summary_patterns(journal.config)
            plan, invalid = plan_runs(records, journal.branch, journal.parsed, extra)
            bad.update(invalid)
            if plan:
                lines, started = [], {}
                reason = journal.pending_gap()
                if reason:
                    last_id += 1
                    lines.append({"id": last_id, "ts": _now(last_ts), "type": "gap",
                                  "agent": HELPER_AGENT, "from": last_id - 1,
                                  "reason": "recording failed: " + reason})
                ts = _now(last_ts)
                for type_, fields, run, start in plan:
                    if start is not None:
                        fields = dict(fields, start=start if isinstance(start, int)
                                      else started[start])
                    last_id += 1
                    lines.append(dict({"id": last_id, "ts": ts},
                                      **_validate(type_, RUN_AGENT, None, None, fields, extra)))
                    if type_ == "gui-test-start":
                        started[run] = last_id
                    result["imported"].append(last_id)
                    if run not in result["runs"]:
                        result["runs"].append(run)
                journal.append(lines)
                if reason:
                    try:
                        journal.marker.unlink()
                    except OSError:
                        pass
    result["skipped"] = {name: str(err) for name, err in sorted(bad.items())}
    result["settled"] = sorted({r["run_id"] + ".json" for r in records}
                               | {name for name, err in bad.items() if not err.retry})
    return result


def _log_skipped_runs(branch, skipped, settled):
    """One line per settled record the import skipped, appended to
    <state dir>/runs-skipped-<branch>.log. The caller reads only records whose (mtime, size)
    changed, so a record is logged once per stamp. Best effort: a log that cannot be written
    loses its lines and nothing else."""
    lines = [(name, why) for name, why in sorted(skipped.items()) if name in settled]
    if not lines:
        return
    try:
        folder = state_dir()
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().astimezone().replace(microsecond=0).isoformat()
        text = "".join("%s %s skipped: %s\n" % (stamp, name, " ".join(why.split()))
                       for name, why in lines)
        with open(folder / ("runs-skipped-%s.log" % re.sub(r"[^\w-]", "_", file_name(branch))),
                  "a", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    except Exception:
        return


def import_runs_if_changed(worktree=None):
    """The hooks' import (SessionStart, Stop, PostToolUse): cheap, silent, never raises. One
    scandir of the runs folder and no git; nothing when the folder is missing or every record
    still has the (mtime, size) the memo in the state dir holds for it. Only the changed records
    are read; one that is unreadable (cut mid-replace) is not memoised and is read again. A
    record that is read for good and skipped (invalid) leaves one line in the state dir's
    runs-skipped-<branch>.log; the report counts the skipped records."""
    try:
        branch, root = branch_and_root(worktree)
        if not branch or not root or journal_dir(root) is None or settings(root)["record"] is not True:
            # no Journal here - not opted in, no config - or this machine does not record it:
            return  # nothing read, nothing written
        current = {}
        with os.scandir(os.path.join(root, *RUNS_DIR)) as entries:
            for entry in entries:
                if entry.name.endswith(".json") and entry.is_file():
                    stat = entry.stat()
                    current[entry.name] = [stat.st_mtime_ns, stat.st_size]
        memo_path = state_dir() / ("runs-%s-%08x.json" % (
            re.sub(r"[^\w-]", "_", file_name(branch)),
            zlib.crc32(os.path.normcase(str(root)).encode("utf-8"))))
        try:
            memo = json.loads(memo_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            memo = {}
        if not isinstance(memo, dict):
            memo = {}
        todo = sorted(name for name, stamp in current.items() if memo.get(name) != stamp)
        if not todo:
            return
        result = import_runs(worktree, names=todo)
        settled = set(result["settled"])
        _log_skipped_runs(branch, result["skipped"], settled)  # before the memo: at least once
        memo = {name: stamp for name, stamp in current.items()
                if name in settled or (name not in todo and memo.get(name) == stamp)}
        _replace(memo_path, json.dumps(memo, sort_keys=True).encode("utf-8"))
    except Exception:  # FileNotFoundError (no runs folder) is the common case
        return


def start(agent, late=False, reason=None, worktree=None):
    """Create the Journal with feature-start (and late-start)."""
    if late and not reason:
        raise TelemetryError("journal.missing_field", "late-start needs --reason",
                             {"field": "reason", "type": "late-start", "required": ["reason"]})
    if reason and not late:
        raise TelemetryError("journal.field_not_allowed", "--reason goes with --late",
                             {"field": "reason", "type": "feature-start",
                              "allowed_fields": ["summary"]})
    journal = Journal(worktree)
    blocked = journal.blocked_reason()
    if blocked == "record_off":  # this machine does not record here: refused first, as ever
        raise _recording_off(journal, blocked)
    if not journal.branch:
        raise TelemetryError("journal.no_branch", "detached HEAD or not a git working tree")
    if blocked:  # Never a Journal at a guessed folder
        raise _recording_off(journal, blocked)
    if is_default_branch(journal.root, journal.branch):  # [journal] default_branch
        raise TelemetryError("journal.master_branch",
                             "a Journal is never started on the default branch %s" % journal.branch)
    commit = (_git(journal.root, "rev-parse", "HEAD") or "").strip()
    extra = summary_patterns(journal.config)
    first = _validate("feature-start", agent, None, None, {"branch": journal.branch, "commit": commit, "schema": 1},
                      extra)
    lines = [first]
    if late:
        lines.append(_validate("late-start", agent, None, None, {"reason": reason}, extra))
    journal.path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with journal.lock():
            _restore(journal, "start")  # a lost Journal comes back: never a second one
            if journal.exists():
                try:
                    last_id = journal.read()[1]
                except TelemetryError:
                    last_id = None
                raise TelemetryError("journal.already_started",
                                     "branch %s already has a Journal" % journal.branch,
                                     {"path": journal.rel, "last_id": last_id})
            ts = _now()
            lines = [dict({"id": n, "ts": ts}, **e) for n, e in enumerate(lines, 1)]
            journal.append(lines, create=True)
    except TelemetryError as err:
        if exit_code_for(err.code) == 4:
            journal.fail(err)
        raise
    try:
        journal.marker.unlink()  # a marker left by an earlier Journal of this name is stale
    except OSError:
        pass
    return {"journal": journal.rel, "ids": [e["id"] for e in lines]}


AUTO_REASON = "[journal] auto_start: work on the branch before its Journal started"


def has_work(root, branch, ignore=None, journal_dir=None):
    """The branch holds work of its own: a commit its default branch has not (origin's copy of it first, else the
    local one) or an uncommitted change other than `ignore` (a path relative to `root`: the edit that called the
    start, letter case as the file system compares it) and other than a file in `journal_dir` (the Journal folder:
    another branch's Journal whose hooks' tail a branch switch carried over is no work of this branch). True when
    neither branch can be read: a start nobody can date is late."""
    entries = (_git(root, "status", "--porcelain", "-z", "--untracked-files=all") or "").split("\0")
    ignore = os.path.normcase(ignore) if ignore else None
    rename_source = False
    for entry in entries:
        if rename_source:  # -z: a rename's or copy's source path follows its target as an entry of its own
            rename_source = False
            continue
        if len(entry) < 4:
            continue
        rename_source = entry[0] in "RC"
        path = entry[3:]
        if journal_dir and path.startswith(journal_dir + "/"):
            continue
        if os.path.normcase(path) != ignore:
            return True
    base = default_branch(root)
    for ref in ("refs/remotes/origin/" + base, "refs/heads/" + base):
        count = _git(root, "rev-list", "--count", "%s..HEAD" % ref)
        if count is not None:
            return count.strip() != "0"
    return True


def auto_skipped(config, branch):
    """`branch` starts with one of the `[journal] auto_start_skip` prefixes (a land line): the project keeps no Journal
    there, whether `auto_start` is on or not. The one copy of the rule: expects_journal and the session-start
    hint (timing) both ask it."""
    return bool(config and branch and any(branch.startswith(p) for p in config.get("auto_start_skip") or []))


def expects_journal(root, config, branch):
    """The branch keeps a Journal at all: a branch, not the default one, no `[journal] auto_start_skip` prefix (a land
    line, auto_skipped). Whether this machine records there is another question (`blocked_reason`)."""
    return bool(branch) and not auto_skipped(config, branch) and not is_default_branch(root, branch)


def auto_start(agent, worktree=None, edited=None):
    """`[journal] auto_start`: start the branch's Journal when this machine records here and the branch - not the
    default one, no `[journal] auto_start_skip` prefix - has none; a late start when the branch already holds work
    (`edited`: the file whose edit called it, not counted as earlier work). -> start()'s answer, or None when nothing
    was started. A refused start leaves a marker beside the failure marker, so later hook calls of the branch ask
    git nothing more; `start` by hand still works. Never raises: the session-start hint stays with the Agent."""
    try:
        journal = Journal(worktree)
        if not journal.branch or journal.blocked_reason() or not journal.config.get("auto_start"):
            return None
        refused = journal.marker.with_suffix(".autostart-refused")
        if journal.present() or refused.exists():
            return None
        if not expects_journal(journal.root, journal.config, journal.branch):  # may ask git: after the file checks
            return None
        ignore = None
        if edited:
            ignore = os.path.relpath(os.path.abspath(edited), str(journal.root)).replace("\\", "/")
        late = has_work(journal.root, journal.branch, ignore, journal.rel.rpartition("/")[0] or None)
        try:
            return start(agent, late=late, reason=AUTO_REASON if late else None, worktree=worktree)
        except TelemetryError as err:
            # a refusal of this branch (not a lock timeout or a failed write, which may pass)
            if err.code != "journal.already_started" and exit_code_for(err.code) != 4:
                refused.parent.mkdir(parents=True, exist_ok=True)
                refused.write_text(err.code, encoding="utf-8")
            return None
    except Exception:
        return None


def _startable(journal):
    """`start` would take the branch: its feature-start passes the same check, the project's summary patterns
    included (a branch name a pattern refuses never gets a Journal)."""
    commit = (_git(journal.root, "rev-parse", "HEAD") or "").strip()
    try:
        _validate("feature-start", "status", None, None, {"branch": journal.branch, "commit": commit, "schema": 1},
                  summary_patterns(journal.config))
    except TelemetryError:
        return False
    return True


def status(worktree=None, expected=False):
    """Never raises. `expected=True` (the `status` command) adds `expected`: the branch keeps a Journal at all
    (expects_journal, and `start` would take it) - a task list's coverage check reports a branch with `reason`
    no_journal only where it is true; and, for such a branch, `work`: has_work's answer (a branch with no work yet
    gets its Journal at its first edit). The hooks leave both out: they may run git, which a hook does once at most."""
    journal = Journal(worktree)
    out = {"branch": journal.branch, "journal": None, "recording": False, "last_id": None,
           "reason": None}
    if expected:
        out["expected"] = False
    if not journal.branch:
        out["reason"] = "no_branch"
        return out
    if expected:
        try:
            out["expected"] = (expects_journal(journal.root, journal.config, journal.branch)
                               and _startable(journal))
        except Exception:  # never raises: an unknown answer is no expectation
            out["expected"] = False
    if journal.exists():
        out["journal"] = journal.rel
        try:
            out["last_id"] = journal.read()[1]
        except TelemetryError:
            out["reason"] = "unreadable"
    reason = journal.off_reason()
    if reason:
        out["reason"] = reason
    out["recording"] = out["reason"] is None
    if expected and out["expected"] and out["reason"] == "no_journal":
        try:
            out["work"] = has_work(journal.root, journal.branch, None, journal.rel.rpartition("/")[0] or None)
        except Exception:  # never raises: unknown work is work, as has_work dates an unknown start late
            out["work"] = True
    return out


# -- the hooks' common failure contract -------------------------------------- Hook events whose
# JSON output can carry additionalContext into the Agent's context. stderr of an exit-0 hook
# reaches nobody; Stop / SubagentStop cannot carry context, so they leave a pending warning that
# the next hook able to carry it emits, even when that hook succeeds.
CONTEXT_EVENTS = ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse",
                  "PostToolUseFailure")


def hook_failed(err, session_id, worktree=None, event=None, stream=None):
    """A recording hook failed: leave the gap marker, warn the Agent once per session (stdout
    JSON of hook `event`), never raise."""
    code = err.code if isinstance(err, TelemetryError) else "journal.internal"
    try:
        journal = Journal(worktree)
        if journal.inert:
            return  # No Journal of ours here, so no marker, no warning state for it
        if not isinstance(err, TelemetryError) or exit_code_for(code) != 4:
            journal.fail(TelemetryError(code, ""))  # the helper did not mark it
        state_dir().mkdir(parents=True, exist_ok=True)
        if event not in CONTEXT_EVENTS:
            _session_file(session_id, "pending").write_text(code, encoding="utf-8")
            return
        with open(_session_file(session_id, "warned"), "x"):
            pass
    except FileExistsError:
        return
    except Exception:
        pass
    warn("[telemetry] recording failed: %s — work continues" % code, event, stream)


def _session_file(session_id, suffix):
    return state_dir() / ("session-%s.%s" % (re.sub(r"[^\w-]", "_", str(session_id or "none")),
                                             suffix))


def pending_warning(session_id, event, stream=None):
    """A hook that can carry context and did not fail: emit the warning a Stop / SubagentStop
    failure left for this session, once per session like any other. Never raises."""
    if event not in CONTEXT_EVENTS:
        return
    try:
        pending = _session_file(session_id, "pending")
        if not pending.exists():  # the common path: one stat
            return
        code = pending.read_text(encoding="utf-8").strip() or "journal.internal"
        pending.unlink()
        with open(_session_file(session_id, "warned"), "x"):
            pass
    except Exception:  # FileExistsError: this session was warned already
        return
    warn("[telemetry] recording failed: %s — work continues" % code, event, stream)


def warn(line, event, stream=None):
    """The hook's stdout answer: the line as the Agent's additionalContext and, for the
    Developer, a systemMessage. UTF-8 bytes (the console code page would mangle the dash)."""
    answer = json.dumps({"systemMessage": line,
                         "hookSpecificOutput": {"hookEventName": event,
                                                "additionalContext": line}},
                        ensure_ascii=False) + "\n"
    try:
        if stream is not None:
            stream.write(answer)
            return
        sys.stdout.flush()
        sys.stdout.buffer.write(answer.encode("utf-8"))
        sys.stdout.buffer.flush()
    except Exception:
        pass


def read_hook_payload():
    return json.loads(sys.stdin.buffer.read().decode("utf-8-sig", "replace"))


# -- CLI --------------------------------------------------------------------------------------
def _usage(message):
    return TelemetryError("journal.usage", message)


def _options(args, flags=()):
    """--name value pairs (and value-less `flags`) -> {name_with_underscores: value}."""
    options, i = {}, 0
    while i < len(args):
        word = args[i]
        if not word.startswith("--") or len(word) < 3:
            raise _usage("unexpected argument %r" % word)
        name = word[2:].replace("-", "_")
        if name in flags:
            options[name], i = True, i + 1
            continue
        if i + 1 >= len(args):
            raise _usage("%s needs a value" % word)
        options[name], i = args[i + 1], i + 2
    return options


def main(argv, out, err=None):
    worktree = None
    if argv[:1] == ["--worktree"]:
        if len(argv) < 2:
            raise _usage("--worktree needs a path")
        worktree, argv = argv[1], argv[2:]
    if not argv:
        raise _usage("command missing: start, record, gap, status or import-runs")
    command, args = argv[0], argv[1:]
    if command == "status":
        result = status(worktree, expected=True)
    elif command == "import-runs":
        opts = _options(args)
        unknown = set(opts) - {"worktree"}
        if unknown:
            raise _usage("import-runs takes --worktree only (not --%s)" % unknown.pop())
        result = import_runs(opts.get("worktree") or worktree)
        for name, why in result.pop("skipped").items():  # one warning per skipped record
            if err is not None:
                err.write(json.dumps({"code": "journal.run_skipped",
                                      "message": "run record %s skipped: %s" % (name, why),
                                      "details": {"file": name}}, ensure_ascii=False) + "\n")
        result.pop("settled")
    elif command == "start":
        opts = _options(args, flags=("late",))
        unknown = set(opts) - {"agent", "late", "reason"}
        if unknown:
            raise _usage("start takes --agent, --late, --reason (not --%s)" % unknown.pop())
        result = start(opts.get("agent"), bool(opts.get("late")), opts.get("reason"), worktree)
    elif command in ("record", "gap"):
        if command == "record":
            if not args or args[0].startswith("--"):
                raise _usage("record needs an Event type")
            type_, args = args[0], args[1:]
        else:
            type_ = "gap"
        opts = _options(args)
        agent, summary = opts.pop("agent", None), opts.pop("summary", None)
        result = append_event(type_, agent, summary, worktree, **opts)
    else:
        raise _usage("unknown command %r" % command)
    out.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


def cli(argv):
    """The command line (../cli.py): main() with UTF-8 stdout and stderr, a refusal as one JSON line on stderr. -> the
    exit code."""
    stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    try:
        code = main(argv, stdout, stderr)
    except TelemetryError as err:
        stderr.write(err.envelope() + "\n")
        code = exit_code_for(err.code)
    except Exception as exc:  # a bug: exit 1, the caller warns once and keeps working
        stderr.write(TelemetryError("journal.internal", "internal error: %s" % type(exc).__name__,
                                    {}).envelope() + "\n")
        code = 1
    stdout.flush()
    stderr.flush()
    return code
