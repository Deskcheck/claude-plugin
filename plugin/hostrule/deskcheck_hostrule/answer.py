"""The host rule's answers A1 to A4 and their reason text: A1 the once-per-session notice where this machine has
no fleet readiness record, A2 an `ask` in a mode that prompts, A3 a `deny` in a mode that does not, A4 the check
cannot run (no decision, a warning).

No answer is ever `allow`: `allow` would skip the test author's normal prompt for that command. "No decision" is
None (no output) or a message without `permissionDecision`, so Claude Code's own permission rules decide."""
from . import record as R
from .classify import EXCEPTION_KINDS, GUI_KINDS, PROTECTED_KINDS, RUNNER_PROGRAMS, RUNNER_VERBS, base_name, tokens

# Modes whose sessions show the hook's `ask` prompt (measured 2026-10-20). `auto` asks by
# ruling. `bypassPermissions` asks too (ruling 2026-11-07): the test author works in it every day, and a deny made them
# leave the mode for each host GUI call. `dontAsk` is chosen to refuse what is not allowed, so it is denied with every
# missing or unknown mode.
PROMPTING_MODES = frozenset(("default", "acceptEdits", "plan", "auto", "bypassPermissions"))

DESCRIPTIONS = {
    "run": "a run",
    "record": "a recording",
    "catalogue": "a catalogue capture",
    "check": "a check against the live application",
    "locate": "a locate sweep against the live application",
    "conformance": "an adapter conformance run against the application",
    "app-start": "starting the application under test",
    "uia-dump": "a UIA dump",
    "readiness-record": "a change to the fleet readiness record",
    "plugin-enablement": "disabling the Deskcheck plugin",
    "hostrule-state": "a change to the host rule's session state",
}
RECORD_PARTS = {
    R.HEALTHY: "This machine has a fleet readiness record, so GUI work runs in the fleet VM.",
    R.NOT_HEALTHY: "This machine has a fleet readiness record that says the fleet is not healthy: repair the fleet, "
                   "or ask the test author for an exception; do not fall back to the desktop.",
    R.UNREADABLE: "The fleet readiness record at {path} cannot be read; it counts as a fleet that is not healthy.",
}
ALTERNATIVES = {
    "app-start": "Start the application in a lane VM through the fleet instead; to drive a lane by hand, put the steps in a .ps1 and run it there with Invoke-GuiFleetLaneScript -Vm <lane> -Path <script>.ps1.",
    "uia-dump": "Start the application in a lane VM through the fleet instead; to drive a lane by hand, put the steps in a .ps1 and run it there with Invoke-GuiFleetLaneScript -Vm <lane> -Path <script>.ps1.",
    "readiness-record": "The record decides where GUI work runs; only the fleet's own commands update it.",
    "plugin-enablement": "Disabling the Deskcheck plugin switches the host rule off.",
    "hostrule-state": "The session state holds the record of each exception the test author allows; only the host "
                      "rule writes it.",
}
WHO = "Only the test author can allow this one call, in this prompt; nothing the agent sets grants it."
NO_JOURNAL = "The exception will not be recorded: this machine does not record the Journal."
NO_PROMPT = ("This session shows no permission prompt, so the call is refused: the test author must switch to a mode "
             "with prompts to allow it.")


def describe(judgement):
    """The action description, followed by `through <file name>` for a script, a scheduled task or a shortcut."""
    text = DESCRIPTIONS[judgement.kind]
    return "%s through %s" % (text, judgement.via) if judgement.via else text


def runner_arguments(judgement):
    """The text after the runner program in the judged segment; a placeholder when the runner sits in a script or a
    task the hook did not take apart."""
    if not judgement.via:
        for token in tokens(judgement.segment):
            if base_name(token.value) in RUNNER_PROGRAMS:
                return judgement.segment[token.end:].strip()
    return "<the runner's arguments in %s>" % (judgement.via or "the call")


def reason(judgement, verdict, path, journal_records=True):
    """The reason text of an `ask` or a `deny`, its parts in a fixed order: the action, the readiness record, the way
    round, who decides and, for an `ask` of a kind whose exception is recorded (EXCEPTION_KINDS: the host rule's session
    state is none) where this machine records no Journal, that the exception will not be recorded. A `deny` passes no
    `journal_records`: its Journal part would concern an exception that cannot be given; answer() ends a deny's text
    with NO_PROMPT."""
    parts = ["Deskcheck host rule: %s on this PC." % describe(judgement), RECORD_PARTS[verdict].format(path=path)]
    if judgement.kind in RUNNER_VERBS:
        parts.append("Run it through the fleet instead: deskcheck-fleet.ps1 run %s." % runner_arguments(judgement))
    else:
        parts.append(ALTERNATIVES[judgement.kind])
    parts.append(WHO)
    if not journal_records and judgement.kind in EXCEPTION_KINDS:
        parts.append(NO_JOURNAL)
    return " ".join(parts)


def answer(judgement, verdict, mode, path, journal_records=True, notice=True):
    """The hook's stdout JSON for a host GUI action or a protected write, or None for no output. `notice` says this is
    the session's first host GUI action without a record (A1 is shown once per session)."""
    if judgement.kind not in GUI_KINDS + PROTECTED_KINDS:
        return None
    if verdict == R.ABSENT:
        if judgement.kind in PROTECTED_KINDS or not notice:
            return None
        action = DESCRIPTIONS[judgement.kind]
        return {"systemMessage": "Deskcheck: %s runs on this PC because it has no fleet readiness record. Once the "
                                 "fleet is set up, GUI work runs in the fleet VM." % action,
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "additionalContext": "Deskcheck host rule: %s on the host is allowed only until this machine has "
                                         "a fleet readiness record (%s). This notice is shown once per session."
                                         % (action, path)}}
    if mode in PROMPTING_MODES:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                       "permissionDecisionReason": reason(judgement, verdict, path, journal_records)}}
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason(judgement, verdict, path) + " "
                                   + NO_PROMPT}}


def why(stage, error=None):
    """`<why>` of A4: the exception class and the stage, never a path in the user's profile."""
    if stage == "deadline":
        return "the classifier's deadline passed"
    return "%s while %s" % (type(error).__name__, stage) if error is not None else stage


def cannot_run(reason_why):
    """A4: the check cannot run, so it is not enforced for this call (no decision, a warning)."""
    return {"systemMessage": "Deskcheck host rule is not enforced on this machine: %s." % reason_why,
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "additionalContext": "Deskcheck host rule is not enforced for this call: %s. Host GUI actions are "
                                     "not refused; run GUI work in the fleet VM anyway when this machine has one."
                                     % reason_why}}
