#!/usr/bin/env python
"""The Autonomy report: every field computed from a branch's Journal, never from memory.

Reads <[journal] dir>/<branch>.jsonl (the folder from the config)
without the lock (a record written mid-read is simply not in this report) and
never writes. Every Event counts as recorded: there are no Corrections; a
`correction` line from an older Journal is an unknown type here and changes nothing.

Contract: journal/README.md. Stdlib only, Python 3.11.

    python <module>/report.py [--branch <name>] [--json] [--events <field>]

Exit codes: 0 report computed (integrity warnings are part of it), 2 usage / report.unknown_field,
3 report.no_journal, 4 report.unreadable.
"""
import io
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

from . import config as journal_config  # stdlib only
from . import helper
from .helper import TelemetryError

EXIT_OK = 0
IDLE_GAP = timedelta(minutes=30)
# A self-fix records a fix already made: its own file edits make a build stale, the Event does not.
STALE_AFTER = ("iteration", "file-edit")
YES, NO, UNKNOWN, NOT_RUN, NOT_APPLICABLE = "YES", "NO", "UNKNOWN", "NOT RUN", "NOT APPLICABLE"

# key -> label, in report order
FIELDS = [
    ("autonomous_completion", "Autonomous completion"),
    ("total_time", "Total time (wall-clock)"),
    ("active_time", "Active time"),
    ("agent_iterations", "Agent iterations"),
    ("build_attempts", "Build attempts"),
    ("gui_test_runs", "GUI test runs"),
    ("agent_self_fixes", "Agent self-fixes"),
    ("human_interventions", "Human interventions"),
    ("intervention_time", "Intervention time"),
    ("regression_runs", "Regression runs"),
    ("regression_failures", "Regression failures"),
    ("final_regression", "Final regression"),
    ("review_independent", "Code review: independent"),
    ("review_iterations", "Code review: iterations"),
    ("review_findings", "Code review: findings"),
    ("review_fixed", "Code review: fixed"),
    ("human_review_required", "Code review: human review required"),
    ("final_review", "Final review"),
    ("final_build", "Final build"),
    ("gui_acceptance", "GUI acceptance"),
    ("knowledge_captured", "Knowledge captured"),
    ("unrecorded_reviews", "Review skills without a review-start"),
]
FIELD_KEYS = [key for key, _ in FIELDS]


def _time(text):
    """The time, or None - also for one without an offset, which ts cannot be compared with
    (written before the helper refused it, it stays in the Journal)."""
    try:
        parsed = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo is not None else None


def duration(seconds):
    seconds = int(round(seconds))
    return "%d:%02d:%02d" % (seconds // 3600, seconds % 3600 // 60, seconds % 60)


def parse(lines):
    """Events from Journal lines (str or dict); a bad line other than the last is skipped and
    reported. Raises ValueError when the last line is not a JSON Event."""
    events, bad = [], []
    lines = [l for l in lines if not (isinstance(l, str) and not l.strip())]
    for number, line in enumerate(lines):
        try:
            event = json.loads(line) if isinstance(line, str) else dict(line)
            event["id"] = int(event["id"])
            events.append(event)
        except (ValueError, KeyError, TypeError):
            if number == len(lines) - 1:
                raise ValueError("last line is not a JSON Event") from None
            bad.append(number + 1)
    return events, bad


class Report:
    def __init__(self, events, bad_lines=(), settings=None, roles=None):
        self.events = events
        # The project's keys: the regression suite, the main app, the skill map's roles
        # - journal_config's defaults and the neutral map when the caller names none.
        settings = settings or journal_config.defaults()
        self.regression_suite = settings["regression_suite"]
        self.main_app = settings["main_app"]
        if roles is None:
            from . import skills
            roles = skills.load()["skills"]
        self.roles = roles
        self.by_id = {e["id"]: e for e in events}
        self.fields = {}
        self.notes = []
        self.bad_lines = list(bad_lines)
        self.skipped_runs = 0  # run records the in-memory read could not use

    def of(self, *types):
        """Events of one of `types`, in Journal order; a verdict Event only from its owner
        (a hand record written before the helper refused it does not count)."""
        return [e for e in self.events if e.get("type") in types and helper.owned(e)]

    def put(self, key, value, ids, **extra):
        self.fields[key] = dict({"value": value, "ids": sorted(set(ids))}, **extra)

    def count(self, key, type_):
        found = self.of(type_)
        self.put(key, len(found), [e["id"] for e in found])


def _merged_seconds(intervals, lo, hi):
    spans = sorted((max(a, lo), min(b, hi)) for a, b in intervals if a and b)
    total, end = 0.0, None
    for a, b in spans:
        if b <= a:
            continue
        if end is None or a > end:
            total += (b - a).total_seconds()
            end = b
        elif b > end:
            total += (b - end).total_seconds()
            end = b
    return total


def times(r):
    first = next((e for e in r.events if e.get("type") == "feature-start"), r.events[0])
    last = r.journal[-1]
    begin, end = _time(first.get("ts")), _time(last.get("ts"))
    for e in r.events[len(r.journal):]:  # a run read from its record ends later
        ts = _time(e.get("ts"))
        if ts and end and ts > end:
            last, end = e, ts
    if not begin or not end:
        r.put("total_time", UNKNOWN, [])
        r.put("active_time", UNKNOWN, [])
        return
    total = max((end - begin).total_seconds(), 0)
    r.put("total_time", duration(total), [first["id"], last["id"]], seconds=total)
    excluded, ids = [], []
    stamps = [(e, _time(e.get("ts"))) for e in r.events]
    if len(r.events) > len(r.journal):
        # Runs read from their records carry the fleet's times but sit after the Journal's
        # Events: the idle-gap scan pairs neighbours, so put them in time order first (stable;
        # an unreadable ts keeps the time before it). Without them the Journal order stays.
        keys, known = [], begin
        for _, ts in stamps:
            known = ts or known
            keys.append(known)
        order = sorted(range(len(stamps)), key=lambda i: keys[i])
        stamps = [stamps[i] for i in order]
    for (a, ta), (b, tb) in zip(stamps, stamps[1:]):
        if ta and tb and tb - ta > IDLE_GAP:
            excluded.append((ta, tb))
            ids += [a["id"], b["id"]]
    for e, ts in stamps:
        if e.get("type") == "gui-test-start":
            # The queue wait ends when the fleet started the run; an imported start's ts is the
            # import time, so started_at wins when the Event has it.
            queued, began = _time(e.get("queued_at")), _time(e.get("started_at")) or ts
            if queued and began and queued < began:
                excluded.append((queued, began))
                ids.append(e["id"])
    active = total - _merged_seconds(excluded, begin, end)
    r.put("active_time", duration(active), sorted(set(ids)), seconds=active)


def counts(r):
    r.count("agent_iterations", "iteration")
    r.count("agent_self_fixes", "self-fix")
    r.count("human_interventions", "human-intervention")
    r.count("knowledge_captured", "knowledge-captured")
    builds = r.of("build")
    outside = any(e.get("outside_agent") is True for e in builds)
    r.put("build_attempts", UNKNOWN if outside else len(builds), [e["id"] for e in builds])

    results, finished = [], set()
    for e in r.of("gui-test"):  # `start` is the dedupe key: a run's first verdict counts
        if e.get("start") is None or e["start"] not in finished:
            results.append(e)
            finished.add(e.get("start"))
    open_starts = [e for e in r.of("gui-test-start") if e["id"] not in finished]
    runs = sorted(results + open_starts, key=lambda e: e["id"])
    suites = {}
    for e in runs:
        suites[e.get("suite")] = suites.get(e.get("suite"), 0) + 1
    detail = ", ".join("%s %d" % (s, n) for s, n in sorted(suites.items(), key=str))
    if open_starts:  # Shown, not only counted
        detail += "; %d NOT RUN (unobserved): %s" % (
            len(open_starts), ", ".join("#%d" % e["id"] for e in open_starts))
        for e in open_starts:
            r.notes.append("GUI test run #%d has no result: NOT RUN (unobserved)" % e["id"])
    r.put("gui_test_runs", len(runs), [e["id"] for e in runs], detail=detail,
          unobserved=[e["id"] for e in open_starts])

    regression = [e for e in results if e.get("suite") == r.regression_suite]
    rids = [e["id"] for e in regression]
    if not regression:
        for key in ("regression_runs", "regression_failures", "final_regression"):
            r.put(key, NOT_RUN, [])
    else:
        failures = [e["id"] for e in regression if e.get("verdict") == "FAIL"]
        r.put("regression_runs", len(regression), rids)
        r.put("regression_failures", len(failures), failures)
        r.put("final_regression", regression[-1].get("verdict", UNKNOWN), [rids[-1]])


def intervention_time(r):
    interventions = r.of("human-intervention")
    total, ids, unknown = 0.0, [], False
    for e in interventions:
        ids.append(e["id"])
        message = r.by_id.get(e.get("message"))
        if not message or message.get("type") != "developer-message":
            unknown = True
            continue
        turn = next((t for t in reversed(r.events)
                     if t["id"] < message["id"] and t.get("type") == "turn-end"), None)
        tm, tt = _time(message.get("ts")), _time(turn.get("ts")) if turn else None
        if not turn or not tm or not tt:
            unknown = True
            continue
        ids += [message["id"], turn["id"]]
        total += min(max((tm - tt).total_seconds(), 0), IDLE_GAP.total_seconds())
    if unknown:
        r.put("intervention_time", UNKNOWN, ids)
    else:
        r.put("intervention_time", duration(total), ids, seconds=total)


def _last(r, *types):
    found = r.of(*types)
    return found[-1] if found else None


def _final(r, key, type_, last=None):
    """The last Event's verdict; NOT RUN when there is none or a later change made it stale."""
    last = last or _last(r, type_)
    if last is None:
        r.put(key, NOT_RUN, [])
        return
    later = [e["id"] for e in r.of(*STALE_AFTER) if e["id"] > last["id"]]
    if later:
        r.put(key, NOT_RUN, [last["id"], later[0]], stale_after=later[0])
    else:
        r.put(key, last.get("verdict", UNKNOWN), [last["id"]])


def _yes_no(flag):
    return YES if flag is True else NO if flag is False else UNKNOWN


def main_app_builds(r):
    """The builds whose evidence names `[journal] main_app` - as a whole name, in any case; every build when the
    project names no main app."""
    builds = r.of("build")
    if not r.main_app:
        return builds
    name = re.compile(r"(?<!\w)%s(?!\w)" % re.escape(r.main_app), re.IGNORECASE)
    return [e for e in builds if name.search(str(e.get("evidence") or ""))]


def verdicts(r):
    # Only a main-app build counts, so a later build of another project cannot hide a main-app
    # FAIL; a branch that never builds it (work on a tool or a test project) counts its last
    # build. No [journal] main_app: the last build.
    main = main_app_builds(r)
    _final(r, "final_build", "build", main[-1] if main else None)
    _final(r, "final_review", "review-complete")

    product = [e for e in r.of("gui-test") if e.get("verdict") in ("PASS", "FAIL")]
    decisions = product + [e for e in r.of("not-applicable") if e.get("what") == "gui-acceptance"]
    if decisions:
        last = max(decisions, key=lambda e: e["id"])
        shown = NOT_APPLICABLE if last["type"] == "not-applicable" else last["verdict"]
        r.put("gui_acceptance", shown, [last["id"]])
    else:
        r.put("gui_acceptance", NOT_RUN, [])

    inputs = [r.fields[k] for k in ("final_build", "final_review", "gui_acceptance")]
    values = [f["value"] for f in inputs]
    if any(v in ("FAIL", NOT_RUN) for v in values):
        overall = NO
    elif UNKNOWN in values:
        overall = UNKNOWN
    else:
        overall = YES
    r.put("autonomous_completion", overall, [i for f in inputs for i in f["ids"]])

    start = _last(r, "review-start")
    r.put("review_independent", _yes_no(start.get("independent")) if start else NOT_RUN,
          [start["id"]] if start else [])
    r.count("review_iterations", "review-iteration")
    r.count("review_fixed", "review-fix")
    findings = r.of("review-finding")
    by_severity = {s: 0 for s in helper.SEVERITIES}
    for e in findings:
        if e.get("severity") in by_severity:
            by_severity[e["severity"]] += 1
    r.put("review_findings", by_severity, [e["id"] for e in findings])
    complete = _last(r, "review-complete")
    r.put("human_review_required",
          _yes_no(complete.get("human_review_required")) if complete else NOT_RUN,
          [complete["id"]] if complete else [])


def unrecorded_reviews(r):
    """A review-role skill-start outside an open review (review-start .. review-complete) and with no review-start
    before the next one (or the end): a review ran but the Agent did not record it. An old Event without a role,
    or with `unmapped` (a directory-scoped name an older plugin recorded, a skill the map learned later or a plugin
    update renamed), takes the skill map's (the project's); any other recorded role stands, whatever the map says
    now."""
    from . import skills
    flagged, open_, reviewing = [], None, False
    for e in r.of("skill-start", "review-start", "review-complete"):
        if e["type"] != "skill-start":
            open_, reviewing = None, e["type"] == "review-start"
        elif reviewing:
            continue
        elif (e.get("role") if e.get("role") not in (None, "", skills.UNMAPPED)
              else skills.lookup(r.roles, e.get("skill"))) == "review":
            if open_ is not None:
                flagged.append(open_)
            open_ = e["id"]
    if open_ is not None:
        flagged.append(open_)
    r.put("unrecorded_reviews", len(flagged), flagged)
    if flagged:
        r.notes.append("Review skill started without a review-start after it: %s - the review's "
                       "Events may be missing." % ", ".join("#%d" % i for i in flagged))


def notes(r):
    ids = [e["id"] for e in r.journal]
    problems = []
    if ids != list(range(1, len(ids) + 1)):
        problems.append("ids do not run 1..%d without a gap" % len(ids))
    stamps = [(e["id"], _time(e.get("ts"))) for e in r.journal]
    for (_, a), (n, b) in zip(stamps, stamps[1:]):
        if a and b and b < a:
            problems.append("time goes back at Event #%d" % n)
            break
    if any(t is None for _, t in stamps):
        problems.append("an Event has no readable time")
    if r.bad_lines:
        problems.append("unreadable line(s) %s skipped" % ", ".join(map(str, r.bad_lines)))
    if problems:
        r.notes.append("Integrity warning: %s - the Journal may have been edited by hand."
                       % "; ".join(problems))
    late = r.of("late-start")
    if late:
        r.notes.append("Late start (Event #%d): every count and time is a lower bound."
                       % late[0]["id"])
    for gap in (e for e in r.events if e.get("type") == "gap"):
        start = r.by_id.get(gap.get("from"))
        r.notes.append("Gap (Event #%d): the span from Event #%s (%s) to #%d (%s) is UNKNOWN - %s."
                       % (gap["id"], gap.get("from"), start.get("ts") if start else "?",
                          gap["id"], gap.get("ts"), gap.get("reason", "no reason given")))
    pending = sorted({e["run"] for e in r.events[len(r.journal):]})
    if pending:
        r.notes.append("GUI run(s) %s read from the fleet's run records, not in the Journal yet "
                       "(the next hook imports them)." % ", ".join(pending))
    if r.skipped_runs:
        r.notes.append("run records skipped: %d - cut, unreadable or invalid, so no run of theirs is "
                       "counted above (a settled one is logged in the state folder's "
                       "runs-skipped-<branch>.log)." % r.skipped_runs)
    r.notes.append("The latest commit's Fact event may be missing from the pushed Journal "
                   "(it is written after the commit).")
    r.notes.append("Append-only is enforced locally only: a history rewrite can remove Events.")


def pending_runs(runs, branch, events, extra=()):
    """The fleet's run records (helper.read_run_records) the Journal does not hold yet,
    as in-memory Events numbered after it, with the fleet's own times as ts (started_at,
    finished_at) - deduplicated by `run` and checked against the project's summary patterns
    (`extra`) exactly as import-runs would. Never written.
    -> ([Event], number of records plan_runs skipped as invalid)."""
    plan, invalid = helper.plan_runs(runs, branch, events, extra)
    records = {rec["run_id"]: rec for rec in runs}
    out, started = [], {}
    for type_, fields, run, start in plan:
        if start is not None:
            fields = dict(fields, start=start if isinstance(start, int) else started[start])
        moment = records[run]["started_at" if type_ == "gui-test-start" else "finished_at"]
        event = dict({"id": events[-1]["id"] + len(out) + 1, "ts": moment},
                     **helper.validate(type_, helper.RUN_AGENT, **fields))
        if type_ == "gui-test-start":
            started[run] = event["id"]
        out.append(event)
    return out, len(invalid)


def compute(lines, runs=(), branch=None, skipped=0, settings=None, roles=None):
    """The report as {"events", "fields": {key: {"value", "ids", ...}}, "notes"}; `runs` are
    run records of `branch` read in memory, counted after the Journal's Events; `skipped`
    is the number of records that read could not use, named in a note with those the
    plan skipped as invalid. `settings`: the checkout's journal_config settings (regression_suite,
    main_app, the summary patterns a pending run's suite is checked with); `roles`: its skill map's
    {skill: role} - the defaults and the neutral map when None."""
    events, bad = parse(lines)
    pending, invalid = pending_runs(runs, branch, events, helper.summary_patterns(settings)) if runs else ([], 0)
    r = Report(events + pending, bad, settings, roles)
    r.journal = events
    r.skipped_runs = skipped + invalid
    if events:
        times(r)
        counts(r)
        intervention_time(r)
        verdicts(r)
        unrecorded_reviews(r)
    notes(r)
    return {"events": r.events, "fields": r.fields, "notes": r.notes,
            "last_id": events[-1]["id"] if events else None}


# -- CLI --------------------------------------------------------------------------------------
def journal_for(branch=None):
    current, root = helper.branch_and_root()
    branch = branch or current
    folder = helper.journal_dir(root) if branch and root else None
    if folder is None:  # no branch, no checkout, or a config that cannot be resolved
        return branch, None
    return branch, Path(root, *folder, helper.file_name(branch) + ".jsonl")


def main(argv, out):
    branch, as_json, events_key, i = None, False, None, 0
    while i < len(argv):
        word = argv[i]
        if word == "--json":
            as_json, i = True, i + 1
        elif word in ("--branch", "--events") and i + 1 < len(argv):
            if word == "--branch":
                branch = argv[i + 1]
            else:
                events_key = argv[i + 1]
            i += 2
        else:
            raise TelemetryError("report.usage", "usage: %s [--branch <name>] [--json] [--events <field>]"
                                 % os.path.basename(__file__))  # the report's own file
    if events_key is not None and events_key not in FIELD_KEYS:
        raise TelemetryError("report.unknown_field", "no report field '%s'" % events_key,
                             {"allowed": FIELD_KEYS})
    branch, path = journal_for(branch)
    if path is None or not path.is_file():
        raise TelemetryError("report.no_journal", "this branch has no Journal, nothing to report",
                             {"branch": branch})
    root = helper.branch_and_root()[1]
    rel = "/".join(helper.journal_dir(root) + (path.name,))
    from . import skills  # the checkout's keys and skill map
    settings, roles = helper.settings(root), skills.load(root)["skills"]
    try:
        data = path.read_bytes().decode("utf-8")
        if data and not data.endswith("\n"):
            raise ValueError("last line is cut")
        lines = data.split("\n")[:-1]  # a line ends at \n only
        try:  # the run records the hooks have not imported yet, read and never written
            runs, unusable = helper.read_run_records(root)  # the checkout, whatever the folder's depth
        except Exception:
            runs, unusable = [], {}
        report = compute(lines, runs, branch, skipped=len(unusable), settings=settings, roles=roles)
    except (OSError, ValueError, UnicodeDecodeError):
        raise TelemetryError("report.unreadable", "Journal %s cannot be read" % rel,
                             {"path": rel}) from None
    if events_key is not None:
        ids = report["fields"].get(events_key, {}).get("ids", [])
        out.write(json.dumps({"field": events_key, "ids": ids}) + "\n")
    elif as_json:
        out.write(json.dumps({"branch": branch, "last_id": report["last_id"],
                              "fields": {k: report["fields"][k]["value"] for k in FIELD_KEYS
                                         if k in report["fields"]},
                              "notes": report["notes"]}, ensure_ascii=False) + "\n")
    else:
        out.write(markdown(branch, report))
    return EXIT_OK


def markdown(branch, report):
    rows = ["Autonomy report - %s (up to Event #%s)" % (branch, report["last_id"]), "",
            "| Field | Value |", "|---|---|"]
    for key, label in FIELDS:
        field = report["fields"].get(key)
        if field is None:
            continue
        shown = field["value"]
        if isinstance(shown, dict):
            shown = ", ".join("%s %s" % kv for kv in shown.items())
        if field.get("detail"):
            shown = "%s (%s)" % (shown, field["detail"])
        rows.append("| %s | %s |" % (label, shown))
    rows += ["", "Notes:"] + ["- " + n for n in report["notes"]]
    return "\n".join(rows) + "\n"


EXITS = {"report.usage": 2, "report.unknown_field": 2, "report.no_journal": 3,
         "report.unreadable": 4}


def cli(argv):
    """The command line (../report.py): main() with UTF-8 stdout and stderr, always CRLF, a refusal as one JSON line on stderr. ->
    the exit code."""
    stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", newline="\r\n")
    stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace", newline="\r\n")
    try:
        code = main(argv, stdout)
    except TelemetryError as err:
        stderr.write(err.envelope() + "\n")
        code = EXITS.get(err.code, 1)
    except Exception as exc:
        stderr.write(TelemetryError("report.internal", "internal error: %s" % type(exc).__name__,
                                    {}).envelope() + "\n")
        code = 1
    stdout.flush()
    stderr.flush()
    return code
