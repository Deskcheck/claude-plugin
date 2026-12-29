#!/usr/bin/env python
"""The Autonomy report: every field computed from a branch's Journal (the gate's verdict from its run log, gatelog),
never from memory.

Reads <[journal] dir>/<branch>.jsonl (the folder from the config)
without the lock (a record written mid-read is simply not in this report) and
never writes the Journal. Every Event counts as recorded: there are no Corrections; a
`correction` line from an older Journal is an unknown type here and changes nothing.

Contract: journal/README.md. Stdlib only, Python 3.11.

    python <module>/report.py [--branch <name>] [--head <commit>] [--json] [--events <field>]
    python <module>/report.py --journal <file> [--through-event <n>] [--json] [--events <field>]

Exit codes: 0 report computed (integrity warnings are part of it), 2 usage / report.unknown_field / report.no_event,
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
from . import gatelog, helper
from .helper import TelemetryError

EXIT_OK = 0
IDLE_GAP = timedelta(minutes=30)
# A self-fix records a fix already made: its own file edits make a build stale, the Event does not.
STALE_AFTER = ("iteration", "file-edit")
SESSION_START = "hook:telemetry_timing"  # timing.AGENT: the hook that can start a Journal before the task's message
COPY = "the Journal read here may end before a later record"
NOT_TOLD = "nothing says that this is the live Journal of its branch"
# The first of these Events is where the work starts: a developer message before it gives the task.
WORK = ("file-edit", "commit", "build", "unit-test", "iteration", "subagent-start", "review-start")
YES, NO, UNKNOWN, NOT_RUN, NOT_APPLICABLE = "YES", "NO", "UNKNOWN", "NOT RUN", "NOT APPLICABLE"

# key -> label, in report order
FIELDS = [
    ("autonomous_completion", "Autonomous completion"),
    ("autonomous_implementation", "Autonomous implementation"),
    ("autonomous_verification", "Autonomous verification"),
    ("autonomous_publication", "Autonomous publication"),
    ("total_time", "Total time (wall-clock)"),
    ("active_time", "Active time"),
    ("agent_iterations", "Agent iterations"),
    ("build_attempts", "Build attempts"),
    ("gui_test_runs", "GUI test runs"),
    ("agent_self_fixes", "Agent self-fixes"),
    ("reproductions", "Reproductions"),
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


def _event(line):
    """The Event of one Journal line (str or dict), its id a number; ValueError, KeyError or TypeError when it is none."""
    event = json.loads(line) if isinstance(line, str) else dict(line)
    event["id"] = int(event["id"])
    return event


def parse(lines):
    """Events from Journal lines (str or dict); a bad line other than the last is skipped and
    reported. Raises ValueError when the last line is not a JSON Event."""
    events, bad = [], []
    lines = [l for l in lines if not (isinstance(l, str) and not l.strip())]
    for number, line in enumerate(lines):
        try:
            events.append(_event(line))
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
        self.gate = None  # gatelog.verdict's answer; None: the caller names none, so nothing is shown
        self.not_live = NOT_TOLD  # why the Journal read is not shown to be the one the hooks write; None: it is
        self.branch = None
        self.skipped_runs = 0  # run records the in-memory read could not use
        self.runs_read = False  # every run record was read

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
    repros = r.of("repro")
    r.put("reproductions", len(repros), [e["id"] for e in repros],
          detail=", ".join("%s %s" % (e.get("platform"), e.get("run")) for e in repros))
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

    regression = [e for e in results if e.get("suite") == r.regression_suite and not e.get("refusal")]
    rids = [e["id"] for e in regression]
    if not regression:
        for key in ("regression_runs", "regression_failures", "final_regression"):
            r.put(key, NOT_RUN, [])
    else:
        failures = [e["id"] for e in regression if e.get("verdict") == "FAIL"]
        r.put("regression_runs", len(regression), rids)
        r.put("regression_failures", len(failures), failures)
        last = _deciding(_last_of_suites(regression))
        r.put("final_regression", last.get("verdict", UNKNOWN), [last["id"]])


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


def _last_build(r):
    """The final build. Only a main-app build counts, so a later build of another project cannot hide a main-app FAIL; a
    branch that never builds it (work on a tool or a test project) counts its last build. No [journal] main_app: the
    last build."""
    main = main_app_builds(r)
    return main[-1] if main else _last(r, "build")


def verdicts(r):
    _final(r, "final_build", "build", _last_build(r))
    _final(r, "final_review", "review-complete")

    decisions = helper.gui_decisions(r.events)
    lasting = {e["id"] for e in _last_of_suites(filter(helper.product_verdict, decisions))}
    decisions = [e for e in decisions if e["id"] in lasting or not helper.product_verdict(e)]
    if decisions:
        last = max(decisions, key=lambda e: e["id"])
        if last.get("suite") not in (None, helper.UNRECORDABLE_SUITE):  # the parts of its suite, a red one first
            last = _deciding([e for e in decisions if e.get("suite") == last.get("suite")])
        shown = NOT_APPLICABLE if last["type"] == "not-applicable" else last["verdict"]
        r.put("gui_acceptance", shown, [last["id"]])
    else:
        r.put("gui_acceptance", NOT_RUN, [])

    # The Events alone, tied to no commit and no checkout
    judged = [(r.fields[k], _why(k, r.fields[k])) for k in INPUTS]
    _judged(r, "autonomous_completion", [i for f, _ in judged for i in f["ids"]],
            [why for f, why in judged if f["value"] in BAD], [(why is None, why) for _, why in judged])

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


INPUTS = ("final_build", "final_review", "gui_acceptance")
BAD = ("FAIL", NOT_RUN)
MISSING = {"final_build": "no build recorded", "final_review": "no review-complete",
           "gui_acceptance": "no GUI run with a product verdict and no not-applicable"}


def _decide(failed, needed):
    """(verdict, [reason]) of an autonomy verdict - the one maker of its YES and NO. `failed`: reasons, each of a record
    that says no. `needed`: (shown, reason not shown) of each fact a YES rests on. NO with a reason in `failed`, YES when
    every entry of `needed` is True itself, else UNKNOWN: a fact nobody showed is never a YES."""
    missing = [str(why) for shown, why in needed if shown is not True]
    reasons = list(dict.fromkeys(failed + missing))
    if failed:
        return NO, reasons
    return (YES, []) if needed and not missing else (UNKNOWN, reasons)


def _judged(r, key, ids, failed, needed):
    """Puts _decide's verdict with every reason it is not YES (`reasons`, the table's `detail`)."""
    value, reasons = _decide(failed, needed)
    r.put(key, value, ids, **({"reasons": reasons, "detail": "; ".join(reasons)} if reasons else {}))


def _why(key, field):
    """Why the input `key` with this `field` keeps a verdict from YES, or None: only the word PASS does not, and for GUI
    acceptance NOT APPLICABLE."""
    value, name = field["value"], "GUI acceptance" if key == "gui_acceptance" else dict(FIELDS)[key].lower()
    if value == "PASS" or (key == "gui_acceptance" and value == NOT_APPLICABLE):
        return None
    text = "%s %s" % (name, value)
    if field.get("stale_after"):
        return "%s (Event #%d came after it)" % (text, field["stale_after"])
    return text if field["ids"] else "%s (%s)" % (text, MISSING[key])


def _integrity(r):
    """What is wrong with the Journal's own Events, read in order: ids 1..N, times that never go back, and this branch's
    `feature-start` at its beginning (any branch's where the caller names none)."""
    ids, problems = [e["id"] for e in r.journal], []
    if ids != list(range(1, len(ids) + 1)):
        problems.append("ids do not run 1..%d without a gap" % len(ids))
    stamps = [(e["id"], _time(e.get("ts"))) for e in r.journal]
    for (_, a), (n, b) in zip(stamps, stamps[1:]):
        if a and b and b < a:
            problems.append("time goes back at Event #%d" % n)
            break
    if any(t is None for _, t in stamps):
        problems.append("an Event has no readable time")
    first = r.journal[0] if r.journal else {}
    if ids and (first.get("type") != "feature-start" or r.branch not in (None, first.get("branch"))):
        problems.append("the first Event is not this branch's feature-start")
    return problems


def _whole(r):
    """([(shown, reason)], gap ids) of a whole read of this branch's Journal: no gap, no line that cannot be read, nothing
    _integrity finds, and a caller that names the branch."""
    gaps, wrong = [e["id"] for e in r.events if e.get("type") == "gap"], _integrity(r)
    return [(not gaps, "a gap in the Journal (%s)" % ", ".join("#%d" % i for i in gaps)),
            (not r.bad_lines, "unreadable lines in the Journal"),
            (not wrong, "; ".join(wrong)),
            (r.branch is not None, "nothing names the branch of this Journal")], gaps


def _at_commit(r, key):
    """The field of the input `key` beside the gate's answer (gatelog.verdict): the last review-complete and, where the
    project names no gate log, the final build count only when recorded after the last change of the code as git dates it.
    With a gate log the Events that make a review stale elsewhere are not asked; without one they are, as git does not
    show a new file nobody added."""
    field = r.fields[key]
    last = None if key == "gui_acceptance" else _last(r, "review-complete") if key == "final_review" else _last_build(r)
    if last is None or (field.get("stale_after") and r.gate.get("log") is False):
        return field
    changed = r.gate.get("changed")
    if changed:
        done, since = _time(last.get("ts")), _time(changed[1])
        if done is None or since is None or done.replace(microsecond=0) <= since:  # git's times are whole seconds
            return {"value": NOT_RUN, "ids": [last["id"]], "older_than": changed[0][:gatelog.SHORT]}
    return {"value": last.get("verdict", UNKNOWN), "ids": [last["id"]]}


def _implementation(r):
    """NO with a human-intervention, on any read. YES needs the live Journal, a whole read, the message that gave the task
    (the first developer message where the session-start hook started the Journal and no work and no turn-end stand before
    it), recorded work, no other message (an approval and a guidance look alike) but the question for this report, and no
    late start."""
    whole, gaps = _whole(r)
    asked = [e["id"] for e in r.of("human-intervention")]
    first = next((e["id"] for e in r.of(*WORK)), None)
    wrote = [e["id"] for e in r.of("developer-message")]
    turn = next((e["id"] for e in r.of("turn-end")), None)
    started = next((e.get("agent") for e in r.of("feature-start")), None)
    given = bool(wrote) and started == SESSION_START and all(e is None or wrote[0] < e for e in (first, turn))
    later = wrote[1:] if given else wrote
    if given and later and _nothing_done_after(r, r.by_id[later[-1]]):
        later = later[:-1]
    late = [e["id"] for e in r.of("late-start")]
    needed = [(r.not_live is None, r.not_live)] + whole + [
        (first is not None, "no work recorded in the Journal"),
        (given, "the message that gave the task is not in the Journal"),
        (not later, "%d developer message(s) after the one that gave the task: approvals or guidance" % len(later)),
        (not late, "a late start (%s)" % ", ".join("#%d" % i for i in late))]
    _judged(r, "autonomous_implementation", asked or later + late + gaps,
            ["%d human intervention(s)" % len(asked)] if asked else [], needed)


def _nothing_done_after(r, message):
    """The developer message `message` is taken for the question this report answers: only the report's own skill and the
    records of runs that were there before it stand after it, no work and no end of a turn."""
    return all(_role(r, e) == "report" if e.get("type") == "skill-start" else _run_before(r, e, message)
               for e in r.events if e["id"] > message["id"])


def _run_before(r, event, message):
    """`event` is of a GUI run shown to be older than `message`: its start stands before the message, or it was queued, or
    had ended, before it. A run the message ordered is work, and so is one that does not say when."""
    if event.get("type") not in ("gui-test-start", "gui-test"):
        return False
    start = event if event["type"] == "gui-test-start" else r.by_id.get(event.get("start"), {})
    if start and start["id"] < message["id"]:
        return True
    at, asked = _time(start.get("queued_at")) or _time(event.get("finished_at")), _time(message.get("ts"))
    return at is not None and asked is not None and at < asked


def _role(r, event):
    """The role of a skill-start. An old Event without a role, or with `unmapped` (a directory-scoped name an older plugin
    recorded, a skill the map learned later or a plugin update renamed), takes the skill map's (the project's); any other
    recorded role stands, whatever the map says now."""
    from . import skills
    role = event.get("role")
    return role if role not in (None, "", skills.UNMAPPED) else skills.lookup(r.roles, event.get("skill"))


def _verification(r):
    """The gate's verdict (the final build where the project names no gate log), the final review and GUI acceptance, each
    shown by git and the Journal. NO with a red gate, and with a FAIL or a missing record where the Journal is the live
    one and goes on after the tip's copy (`whole`): any other read may end before the record that decides."""
    gate, build = r.gate, r.gate.get("log") is False
    whole, gaps = _whole(r)
    decides = r.not_live is None and gate.get("whole") is True
    failed = [gate["reason"]] if gate["value"] == "FAIL" else []
    needed = [(gate.get("placed") is True if build else gate["value"] == "PASS", gate["reason"]),
              (bool(gate.get("changed")) or gate["value"] != "PASS" and not gate.get("placed"),
               "the last change of the code is not known")]
    ids = []
    for key in INPUTS if build else INPUTS[1:]:
        field = _at_commit(r, key)
        why = _why(key, field)
        if why and field.get("older_than"):
            why = "%s NOT RUN (Event #%d is not later than %s, the last change of the code)" \
                % (dict(FIELDS)[key].lower(), field["ids"][0], field["older_than"])
        if why and not decides:
            why = "%s: %s" % (why, COPY)
        # a build older than the change is one git cannot tie to it (built, then committed), and a run record that was not
        # read may be the GUI run asked for: not shown, but not missing
        unsure = field.get("older_than") if key == "final_build" else key == "gui_acceptance" and r.runs_read is not True
        if decides and field["value"] in BAD and not unsure:
            failed.append(why)
        needed.append((why is None, why))
        ids += field["ids"]
    start, complete = _last(r, "review-start"), _last(r, "review-complete")
    opened = start is not None and (complete is None or complete["id"] < start["id"])
    if opened:
        r.notes.append("The review started at Event #%d has no review-complete after it." % start["id"])
    # without any review-complete the final review is not shown already
    needed.append((not opened or complete is None, "a review still open (#%d)" % (start["id"] if start else 0)))
    since = complete["id"] if complete and not opened else None  # an open review is named above
    skills_after = [] if since is None else [i for i in r.fields["unrecorded_reviews"]["ids"] if i > since]
    after = [] if since is None else [e["id"] for e in r.of("review-finding", "review-iteration") if e["id"] > since]
    red = [e for e in _red_suites(r) if e["id"] not in ids]  # the one that decides GUI acceptance is named above
    lost, unseen = _runs_without_verdict(r)
    needed += [(r.not_live is None, r.not_live)] + whole + [
        (not skills_after, "a review skill started after the last review-complete, the review's Events may be missing (%s)"
         % ", ".join("#%d" % i for i in skills_after)),
        (not after, "review Events after the last review-complete (%s)" % ", ".join("#%d" % i for i in after)),
        (not red, "; ".join("the last GUI run of '%s' is a FAIL (#%d)" % (_run_name(e), e["id"]) for e in red)),
        (not lost, "; ".join("the last GUI run of '%s' has no product verdict (#%d)" % (_run_name(e), e["id"])
                             for e in lost)),
        (not unseen, "a later GUI run without a product verdict (%s)" % ", ".join("#%d" % i for i in unseen)),
        (r.runs_read is True, "not every GUI run record was read")]
    _judged(r, "autonomous_verification", ids + skills_after + after + [e["id"] for e in red + lost] + unseen + gaps,
            failed, needed)


def _red_suites(r):
    """The FAIL of each suite whose last product verdict it is. A green run of another suite does not lift it."""
    return [e for e in _last_of_suites(filter(helper.product_verdict, r.events)) if e["verdict"] == "FAIL"]


def _deciding(parts):
    """Of the last runs of a suite's parts the one that speaks for the suite: a FAIL, then a run without a result."""
    return max(parts, key=lambda e: (e.get("verdict") == "FAIL", e.get("verdict") != "PASS", e["id"]))


def _run_name(e):
    return " ".join(str(e[k]) for k in ("suite", "scope") if e.get(k) is not None)


# What `run case <name>` may add and still run that case on the same application
_CASE_SETUP = re.compile(r"""--(?:suite|database) (?:'(?:[^']|'')*'|"[^"]*"|\S+)""")


def _last_of_suites(runs):
    """The last of the ended `runs` of each suite, by the time it ended: run records are taken in in the order they were
    queued. Another scope (a shard, a suite list, a database) is another suite. A run whose suite's name or scope was not
    kept is a suite of its own, so nothing lifts it. Two runs nobody can or will repeat as they were:
    a command line the runner refused (exit 2) ran no part, so it takes the place of no run and any later run of its suite
    stands for it; `run case x` alone is red or gives no result where x needs its suite's fixture or a named database, so a
    later green run of x with its suite or database stands for it. A run whose command names something the
    project does not have (`refusal`) is no run of any suite: _runs_without_verdict names it."""
    last, refused = {}, {}
    for e in runs:
        if e.get("refusal"):
            continue
        suite, scope = e.get("suite"), e.get("scope")
        hidden = suite in (None, helper.UNRECORDABLE_SUITE) or scope == helper.UNRECORDABLE_SCOPE
        key = ("run", e["id"]) if hidden else ("suite", str(suite), str(scope or ""))
        kept = refused if e.get("exit_code") == 2 else last
        if key not in kept or _not_before(e, kept[key]):
            kept[key] = e

    def stood_for(e, by):
        return e.get("suite") not in (None, helper.UNRECORDABLE_SUITE) and any(
            o.get("suite") == e["suite"] and _not_before(o, e) and by(o) for o in last.values())

    return [e for e in last.values() if not (
        str(e.get("suite")).startswith("case:") and e.get("scope") is None and e.get("verdict") != "PASS"
        and stood_for(e, lambda o: o.get("verdict") == "PASS" and _CASE_SETUP.fullmatch(str(o.get("scope") or ""))))
    ] + [e for e in refused.values() if not stood_for(e, lambda o: True)]


def _not_before(run, other):
    """Whether `run` ended when `other` did or later; also where one of the times is not known."""
    return _ended(run) is None or _ended(other) is None or _ended(run) >= _ended(other)


def _ended(run):
    return _time(run.get("finished_at")) or _time(run.get("ts"))


def _runs_without_verdict(r):
    """([the last ended run of each suite that gave no product verdict, and each run whose command names nothing the
    project has with no product verdict, of whichever suite, after it], [ids of the runs that started after the last GUI
    verdict and did not end]); nothing where no verdict decides GUI acceptance, which is NOT RUN then."""
    decided = max([e["id"] for e in helper.gui_decisions(r.events)], default=None)
    if decided is None:
        return [], []
    ended = {e.get("start") for e in r.of("gui-test")}
    verdicts = [e for e in r.events if helper.product_verdict(e)]
    unknown = [e for e in r.of("gui-test") if e.get("refusal")
               and not any(_not_before(o, e) for o in verdicts)]
    return ([e for e in _last_of_suites(filter(helper.runs_tests, r.of("gui-test"))) if not helper.product_verdict(e)]
            + unknown,
            [e["id"] for e in r.of("gui-test-start")
             if e["id"] > decided and e["id"] not in ended and helper.runs_tests(e)])


def autonomy(r):
    """The autonomy verdict in three parts, each with its reasons; after verdicts(). Publication: the Journal holds no
    landing, so never shown."""
    if r.gate is None:
        r.gate = {"value": UNKNOWN, "left": [], "bad": 0, "reason": "nothing names the gate of this project"}
    _implementation(r)
    _verification(r)
    _judged(r, "autonomous_publication", [], [], [(False, "the landing is not in the Journal")])
    if r.gate["value"] == "PASS":
        r.notes.append("The gate log: %s." % r.gate["reason"])
    if r.gate["left"]:
        r.notes.append("That gate run skipped or left something out in: %s." % ", ".join(r.gate["left"]))
    if r.gate["bad"]:
        r.notes.append("The gate log has %d line(s) that cannot be read." % r.gate["bad"])


def unrecorded_reviews(r):
    """A review-role skill-start outside an open review (review-start .. review-complete) and with no review-start
    before the next one (or the end): a review ran but the Agent did not record it."""
    flagged, open_, reviewing = [], None, False
    for e in r.of("skill-start", "review-start", "review-complete"):
        if e["type"] != "skill-start":
            open_, reviewing = None, e["type"] == "review-start"
        elif reviewing:
            continue
        elif _role(r, e) == "review":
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
    problems = _integrity(r)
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


def compute(lines, runs=(), branch=None, skipped=None, settings=None, roles=None, gate=None,
            not_live=NOT_TOLD):
    """The report as {"events", "fields": {key: {"value", "ids", ...}}, "notes"}; `runs` are
    run records of `branch` read in memory, counted after the Journal's Events; `skipped`
    is the number of records that read could not use, named in a note with those the
    plan skipped as invalid; None: nobody read them. `settings`: the checkout's journal_config settings (regression_suite,
    main_app, the summary patterns a pending run's suite is checked with); `roles`: its skill map's
    {skill: role} - the defaults and the neutral map when None; `gate`: gatelog.verdict's answer; `not_live`: why
    the Journal read is not shown to be the one the hooks write now, None when it is. What a caller does not name is not
    shown, so no autonomy verdict is YES by a default (`autonomous_completion` rests on the Events alone)."""
    events, bad = parse(lines)
    pending, invalid = pending_runs(runs, branch, events, helper.summary_patterns(settings)) if runs else ([], 0)
    r = Report(events + pending, bad, settings, roles)
    r.journal = events
    r.skipped_runs = (skipped or 0) + invalid
    r.runs_read = skipped == 0 and not invalid
    r.gate, r.not_live, r.branch = gate, not_live, branch
    if events:
        times(r)
        counts(r)
        intervention_time(r)
        verdicts(r)
        unrecorded_reviews(r)
        autonomy(r)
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


def _not_live(journal, branch, here):
    """Why the Journal of `branch` read in the checkout of `journal` (helper.Journal) is not shown to be the one the hooks
    write now, or None when it is: the branch is checked out here (`here`), this machine records here, and no failed recording
    waits for its gap (its marker is there, whatever it holds)."""
    if not here:
        return gatelog.not_own(branch)
    blocked = journal.blocked_reason()
    if blocked:
        return "this machine does not record here (%s), so the Journal read is a copy" % blocked
    try:
        os.lstat(journal.marker)
    except (FileNotFoundError, NotADirectoryError):  # NotADirectoryError: no usable state folder, on POSIX
        return None
    except OSError:
        pass
    return "a recording failed here, and its gap is not in the Journal yet"


def _whole_lines(data):
    """The lines of a Journal's bytes `data`; ValueError when they are no UTF-8 or the last line is cut."""
    *lines, tail = data.decode("utf-8").split("\n")  # a line ends at \n only
    if tail:
        raise ValueError("last line is cut")
    return lines


def _through(data, last):
    """The bytes `data` of a Journal up to and with the line of the Event whose id is `last` (the first line that holds it).
    What comes after that line is not decoded. The one place that says where a span ends: file_report gives its length on."""
    at, seen = 0, None
    while (end := data.find(b"\n", at)) >= 0:  # a line ends at \n only
        line, at = data[at:end].decode("utf-8"), end + 1
        try:
            seen = _event(line)["id"]
        except (ValueError, KeyError, TypeError):
            continue
        if seen == last:
            return data[:at]
    if data[at:]:
        raise ValueError("last line is cut")  # it may hold the Event
    raise TelemetryError("report.no_event", "the Journal holds no Event %d" % last, {"last_id": seen})


def file_report(path, through=None):
    """(branch, report) of the Journal file `path`, whole or up to Event `through`: a copy, so it is tied to no checkout -
    no run record, no gate log - and its branch is the one its feature-start names. The checkout the report runs in, if
    any, gives only the settings (main app, regression suite) and the skill map. The report's `span_bytes` is the length of
    what was read, from the file's start: a caller that keeps the span copies that many bytes."""
    if not path.is_file():
        raise TelemetryError("report.no_journal", "'%s' is not a file" % path.name, {"path": path.name})
    from . import skills
    _, root = helper.branch_and_root()
    settings = helper.settings(root) if root else journal_config.defaults()
    roles = (skills.load(root) if root else skills.load())["skills"]
    try:
        data = path.read_bytes()
        if through is not None:
            data = _through(data, through)
        lines = _whole_lines(data)
        start = next((e for e in parse(lines)[0] if e.get("type") == "feature-start"), {})
        branch = start.get("branch") or path.stem
        why = "a Journal file given with --journal is a copy, tied to no checkout"
        report = compute(lines, branch=branch, settings=settings, roles=roles, not_live=why,
                         gate={"value": UNKNOWN, "left": [], "bad": 0, "reason": why})
    except (OSError, ValueError):  # a UnicodeDecodeError is a ValueError
        raise TelemetryError("report.unreadable", "Journal %s cannot be read" % path.name, {"path": path.name}) from None
    report["span_bytes"] = len(data)
    report["notes"].insert(0, "Read from the Journal file %s up to Event #%s; no run record of a checkout was read."
                           % (path.name, report["last_id"]))
    return branch, report


def main(argv, out):
    branch, as_json, events_key, head, i = None, False, None, None, 0
    journal_file, through = None, None
    while i < len(argv):
        word = argv[i]
        if word == "--json":
            as_json, i = True, i + 1
        elif word == "--head" and i + 1 < len(argv):
            head, i = argv[i + 1], i + 2
        elif word in ("--branch", "--events") and i + 1 < len(argv):
            if word == "--branch":
                branch = argv[i + 1]
            else:
                events_key = argv[i + 1]
            i += 2
        elif word == "--journal" and i + 1 < len(argv):
            journal_file, i = argv[i + 1], i + 2
        elif word == "--through-event" and i + 1 < len(argv) and re.fullmatch("[0-9]{1,18}", argv[i + 1]):
            through, i = int(argv[i + 1]), i + 2
        else:
            raise _usage()
    if journal_file is None and through is not None or journal_file is not None and (
            branch is not None or head is not None):
        raise _usage()
    if events_key is not None and events_key not in FIELD_KEYS:
        raise TelemetryError("report.unknown_field", "no report field '%s'" % events_key,
                             {"allowed": FIELD_KEYS})
    if journal_file is not None:
        branch, report = file_report(Path(journal_file), through)
    else:
        branch, report = checkout_report(branch, head)
    if events_key is not None:
        ids = report["fields"].get(events_key, {}).get("ids", [])
        out.write(json.dumps({"field": events_key, "ids": ids}) + "\n")
    elif as_json:
        span = {"span_bytes": report["span_bytes"]} if "span_bytes" in report else {}
        out.write(json.dumps({"branch": branch, "last_id": report["last_id"], **span,
                              "fields": {k: report["fields"][k]["value"] for k in FIELD_KEYS
                                         if k in report["fields"]},
                              "reasons": {k: f["reasons"] for k, f in report["fields"].items() if f.get("reasons")},
                              "notes": report["notes"]}, ensure_ascii=False) + "\n")
    else:
        out.write(markdown(branch, report))
    return EXIT_OK


def _usage():
    name = os.path.basename(__file__)  # the report's own file
    return TelemetryError("report.usage", "usage: %s [--branch <name>] [--head <commit>] [--json] [--events <field>], or "
                                          "%s --journal <file> [--through-event <n>] [--json] [--events <field>]" % (name, name))


def checkout_report(branch, head):
    """(branch, report) of `branch` (None: the current one) from the Journal of the checkout the report runs in, with the
    run records its hooks have not imported yet; `head` names the commit the gate log is asked about."""
    branch, path = journal_for(branch)
    if path is None or not path.is_file():
        details = {"branch": branch}
        here = helper.Journal()
        if here.refused or here.foreign:  # not the project's own: the word the helper's status gives
            details["reason"] = here.blocked_reason()
        raise TelemetryError("report.no_journal", "this branch has no Journal, nothing to report", details)
    journal = helper.Journal()  # of the checkout the report runs in; its branch is None when HEAD is detached
    root, own = journal.root, journal.branch == branch
    folder = "/".join(helper.journal_dir(root))
    rel = "%s/%s" % (folder, path.name)
    from . import skills  # the checkout's keys and skill map
    settings, roles = helper.settings(root), skills.load(root)["skills"]
    if head is not None and not settings["gate_log"]:
        raise TelemetryError("report.usage", "--head needs a gate log: the project names none that can be used "
                                             "([journal] gate_log)")
    try:
        lines = _whole_lines(path.read_bytes())
        try:  # the run records the hooks have not imported yet, read and never written
            runs, unusable = helper.read_run_records(root)  # the checkout, whatever the folder's depth
        except Exception:
            runs, unusable = [], None
        gate = gatelog.unread()
        if settings["settings_read"]:
            gate = gatelog.refused() if settings["gate_log_refused"] else gatelog.verdict(
                root, settings["gate_log"], branch, rel, folder, lines, own, head)
        report = compute(lines, runs, branch, skipped=None if unusable is None else len(unusable), settings=settings,
                         roles=roles, gate=gate, not_live=_not_live(journal, branch, own))
    except (OSError, ValueError, UnicodeDecodeError):
        raise TelemetryError("report.unreadable", "Journal %s cannot be read" % rel,
                             {"path": rel}) from None
    return branch, report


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
        rows.append("| %s | %s |" % (label, str(shown).replace("|", "\\|")))  # a platform is free text
    rows += ["", "Notes:"] + ["- " + n for n in report["notes"]]
    return "\n".join(rows) + "\n"


EXITS = {"report.usage": 2, "report.unknown_field": 2, "report.no_event": 2, "report.no_journal": 3,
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
