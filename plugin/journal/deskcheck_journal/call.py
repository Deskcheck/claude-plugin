"""One hook call, read from its payload once.

Each hook entry - fastpath.launch (the guard and facts hooks, before either pre-filter), timing.cli and the host rule's
session_start.main - builds the call's Call before anything else reads the payload, and every module asks the Call:
this is the one module that reads the payload's cwd, tool_input.file_path / notebook_path and transcript_path (an AST
test holds that). The Call hands out three things and keeps the two checkouts apart:

    folder    the call's folder as text (the payload's cwd, else CLAUDE_PROJECT_DIR, else this process's folder): where
              a command's relative paths (-C, cd) are walked from, and the base a relative file_path is made absolute
              on, once, here (file_abs);
    subject   the repository at or above the call's folder, found through pathgate; it may be foreign. It drives what
              the call is about: the guard's rules, the Journal folders it names and lists, the checkout a commit runs
              in.
    record    the own checkout object (ownrepo.Own) whose Journal is written and where git may run, or None. It is the
              subject when the subject is own; None when the session's folder is in no own checkout - then nothing is
              recorded and no git runs (the maintainer's ruling, 2026-12-18), so timing stamps are lost meanwhile.

A Fact is recorded and a Journal staged only where the two are the same checkout (record not None), and a commit's
checkout is compared with the record by pathgate.same() (two spellings of one folder are one). The transcript's path is
checked by its form and taken only under the user's Claude Code folder, where Claude Code writes it
(pathgate.relative(): by the text, or across spellings by identity). The checkouts are found on first use and kept:
a call that skips at the pre-filter by text alone never walks the disk.

Stdlib only; light enough for the fast path."""
import json
import os
import re

from . import ownrepo, pathgate

_UNSET = object()


class Call:
    """See the module's docstring. Built by of(payload); fields are text as the payload gave it, the checkouts on
    first use."""

    def __init__(self, payload):
        payload = payload if isinstance(payload, dict) else {}
        self.payload = payload
        self.event = payload.get("hook_event_name")
        self.tool = payload.get("tool_name")
        tool_input = payload.get("tool_input")
        self.tool_input = tool_input if isinstance(tool_input, dict) else {}
        self.session_id = payload.get("session_id")
        cwd = payload.get("cwd")
        self.cwd = cwd if isinstance(cwd, str) else ""  # the payload's own cwd, as text ("" without one)
        self.folder = self.cwd or pathgate.project_dir() or os.getcwd()
        path = self.tool_input.get("file_path") or self.tool_input.get("notebook_path")
        self.file_path = path if isinstance(path, str) else ""
        # the entry's one base for the file: made absolute on the call's folder once, here ("" without a file)
        self.file_abs = os.path.abspath(os.path.join(self.folder, self.file_path)) if self.file_path else ""
        transcript = payload.get("transcript_path")
        self.transcript_text = transcript if isinstance(transcript, str) else ""
        self._subject = self._record = self._transcript = self._origin = _UNSET

    @property
    def command(self):
        command = self.tool_input.get("command")
        return command if isinstance(command, str) else ""

    @property
    def subject_root(self):
        """The repository at or above the call's folder (pathgate: a path it refuses has none), own or foreign; None
        outside any."""
        if self._subject is _UNSET:
            self._subject = ownrepo.repo_root(self.folder)
        return self._subject

    @property
    def record(self):
        """The own checkout (ownrepo.Own) the call records in - the subject, when it is own - or None. Without
        CLAUDE_PROJECT_DIR the subject stands for the project."""
        if self._record is _UNSET:
            root = self.subject_root
            self._record = ownrepo.checkout(root, base=root) if root else None
        return self._record

    @property
    def record_root(self):
        return self.record.root if self.record is not None else None

    @property
    def transcript(self):
        """transcript_path when it is a plain local path by its form (pathgate.form) under the user's Claude Code
        folder (CLAUDE_CONFIG_DIR, else ~/.claude), where Claude Code writes it; else None. Under it by the text when
        both are spelled alike; else one of the path's folders is the Claude Code folder by pathgate.same() (an 8.3 or
        junction spelling of the user's folder, the long form in the payload)."""
        if self._transcript is _UNSET:
            self._transcript = None
            try:
                path = pathgate.form(self.transcript_text) if self.transcript_text else None
                claude = pathgate.form(pathgate.claude_config())
            except OSError:
                path = None
            if path and pathgate.relative(path, claude):
                self._transcript = path
        return self._transcript

    @property
    def origin(self):
        """Where the call's Events came from: session_id, tool_use_id, model, effort and cli_version as the payload and
        the transcript give them, a value without a source left out; the helper checks each (helper.origin_fields).
        Asked only when an Event is recorded: the version reads the transcript's end."""
        if self._origin is _UNSET:
            values = {"session_id": self.session_id, "tool_use_id": self.payload.get("tool_use_id"),
                      "model": self.payload.get("model"),
                      "effort": _effort(self.payload),
                      "cli_version": self._cli_version()}
            self._origin = {k: v for k, v in values.items() if v is not None}
        return self._origin

    def _cli_version(self):
        """The `version` of the transcript line that holds this very tool call, in the transcript's last part, or None.
        Measured on Claude Code 2.1.354: that line is written before the call's PreToolUse, while no payload field and
        no environment variable of the hook names the version for sure (AI_AGENT is inherited from the shell that
        started Claude Code). The newest line would not do: after a resume it may be an older version's. The
        transcript's form is not documented, so whatever is not as expected gives None, or the next line that names
        the call: it never costs the Event."""
        call, path = self.payload.get("tool_use_id"), self.transcript
        if not path or not isinstance(call, str) or not call:
            return None
        agent = self.payload.get("agent_id")
        if agent:  # a subagent's calls are in its own transcript, beside the session's
            if not isinstance(agent, str) or not re.fullmatch(r"[0-9A-Za-z_-]{1,100}", agent):
                return None
            path = os.path.join(os.path.splitext(path)[0], "subagents", "agent-%s.jsonl" % agent)
        from . import background
        try:
            with pathgate.open_binary(path) as fh:
                fh.seek(background.launch_offset(path))
                lines = fh.read(background.CHUNK).split(b"\n")
        except Exception:
            return None
        needle = call.encode("utf-8", "replace")
        for line in reversed(lines):
            if needle not in line:
                continue
            try:
                entry = json.loads(line)
                if entry["type"] == "assistant" and any(
                        block["type"] == "tool_use" and block["id"] == call for block in entry["message"]["content"]):
                    return entry.get("version")
            except Exception:  # a RecursionError too: a deeply nested line
                continue
        return None

    def file_checkout(self):
        """The repository that holds the file (file_abs), through pathgate, or None."""
        return ownrepo.repo_root(os.path.dirname(self.file_abs)) if self.file_abs else None


def _effort(payload):
    """The payload's effort level (`effort` is a table: {"level": "high"}), or None."""
    effort = payload.get("effort")
    return effort.get("level") if isinstance(effort, dict) else None


_LAST = []  # [(payload, signature, Call)]: the call last asked about - one hook process, one payload


def _signature(payload):
    """What a Call is built from, to tell a payload changed in place (a test's) from the same one."""
    if not isinstance(payload, dict):
        return None
    tool_input = payload.get("tool_input")
    tool_input = tool_input if isinstance(tool_input, dict) else {}
    return (pathgate.project_dir(), payload.get("cwd"), payload.get("transcript_path"),
            payload.get("hook_event_name"), payload.get("tool_name"), payload.get("session_id"),
            payload.get("tool_use_id"), payload.get("agent_id"), payload.get("model"), _effort(payload),
            tool_input.get("command"),
            tool_input.get("file_path"), tool_input.get("notebook_path"))


TAG = "<task-notification>"  # what the prompt of a background task's completion notice starts with


def is_notification(text):
    """Whether a prompt is a background task's completion notice, not the Developer's: nothing but its text tells it
    apart. The text is tested, never kept."""
    return isinstance(text, str) and text.lstrip().startswith(TAG)


def of(payload):
    """The Call of `payload`, built once per payload object (built again when what it reads changed)."""
    signature = _signature(payload)
    if _LAST and _LAST[0][0] is payload and _LAST[0][1] == signature:
        return _LAST[0][2]
    built = Call(payload)
    _LAST[:] = [(payload, signature, built)]
    return built


def forget():
    """No call kept (a test that drives several payloads in one process)."""
    _LAST.clear()
