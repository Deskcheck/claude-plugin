"""The host rule's session state: `<state>/<session_id>/` with `notice`, `app.json` and the exception markers
`ask-<tool_use_id>.json`, where `<state>` is `deskcheck-hostrule` in the temp folder, or `deskcheck-hostrule-state` in
the user's cache folder when the temp folder's is not private to the user (deskcheck_hostrule.state_dir), or nowhere
when that one is not either (pathgate.NO_FOLDER: every write there fails). Every marker also has a spare copy in
`<cache folder>/deskcheck-hostrule-spare/<session_id>/` (pathgate.hostrule_spare_dir()), so losing either folder (a
temp folder wiped, the call's own delete) loses no Event.

Losing the state costs a repeated notice or a toml read again, never an exception: a failed write is ignored. A
session_id that is no plain folder name keeps no state at all (deskcheck_hostrule.session_dir)."""
import json
import os
import re
from datetime import datetime

from . import app_overrides, find_toml, marker_path, pathgate, read_cache, session_dir, toml_key

NOTICE = "notice"
APP = "app.json"
TOML_LIMIT = 1 << 20  # a deskcheck.toml
MARKER_LIMIT = 64 * 1024


def _write(folder, name, text):
    try:
        pathgate.write_text(os.path.join(folder, name), text)
    except OSError:
        pass


def app(data):
    """(exe, process) of the nearest deskcheck.toml's [app] table, each None when unset; (None, None) without a toml;
    then the environment's overrides (app_overrides). The toml is read with tomllib only on a cache miss, then cached
    in the session's app.json under its time and size; the overrides are applied on every call, never cached."""
    key = toml_key(find_toml(data))
    if key is None:
        return app_overrides(None, None)
    folder = session_dir(data)
    cached = read_cache(folder, key) if folder else None
    if cached is not None:
        return app_overrides(*cached)
    import tomllib
    table = tomllib.loads(pathgate.read_bytes(key[0], TOML_LIMIT).decode("utf-8")).get("app") or {}
    exe, process = (v if isinstance(v, str) else None for v in (table.get("exe"), table.get("process")))
    exe = re.split(r"[\\/]", exe)[-1] if exe else exe  # the classifier reads the file name only
    if folder:
        _write(folder, APP, json.dumps({"toml": key[0], "mtime": key[1], "size": key[2], "exe": exe,
                                        "process": process}))
    return app_overrides(exe, process)


def noticed(data):
    """True once the session has shown A1."""
    folder = session_dir(data)
    return bool(folder) and pathgate.exists(os.path.join(folder, NOTICE))


def mark_noticed(data):
    folder = session_dir(data)
    if folder:
        _write(folder, NOTICE, "")


def write_marker(data, action):
    """With an `ask`: the call's exception marker, the action and the time asked, and its spare copy (marker_path):
    take_marker finds one while either folder is left."""
    asked_at = datetime.now().astimezone().isoformat(timespec="seconds")
    for path in (marker_path(data), marker_path(data, spare=True)):
        if path:
            _write(os.path.dirname(path), os.path.basename(path), json.dumps({"action": action, "asked_at": asked_at}))


def take_marker(data):
    """The action of the call's exception marker, which is deleted; None without a marker, with one that cannot be
    read, or with one whose action is none the rule asks about. The spare copy (write_marker) is taken first: claimed,
    read, then the marker in the state folder deleted and only then the spare copy, under its claim - a second hook
    finds the claim, or later neither copy (the helper's once-per-call check then holds for a use taken from the
    question). A look makes no folder. A spare copy that is gone, or cannot be
    claimed or read, leaves the marker in the state folder, which is taken then, and the spare copy deleted; one
    that another hook has deleted meanwhile means that hook has the call. Where this hook
    can neither claim nor delete the spare copy, a second hook that can takes the call again: never lost, and the
    helper's check keeps one Event of a call with an id. A claim
    that stands is another hook's, also when that hook was killed under it, as nothing tells it from a slow hook: None,
    and the question may still name the use. A declined call runs no PostToolUse, so its markers stay until the
    session folder is cleaned up."""
    path, spare = marker_path(data, make=False), marker_path(data, spare=True, make=False)
    if spare and pathgate.exists(spare):
        action = _take(spare, also=path)
        if action is not _UNREAD:
            return action
        action = _take(path)
        if action is _UNREAD or action is None:
            return None  # nothing taken here: the spare copy stays for a hook that can claim it
        try:
            pathgate.remove(spare)  # else the other copy's hook, whose claim may work, takes the call again
        except FileNotFoundError:
            return None  # that hook has read and deleted it: the call is its
        except OSError:
            pass
        return action
    if not path or not pathgate.exists(path):
        return None
    action = _take(path)
    return None if action is _UNREAD else action


_UNREAD = object()  # _take: no other hook's claim stood, but this hook could not claim the marker or read it


def _take(path, also=None):
    """The action of the marker at `path`, which is deleted, after `also` (take_marker); None when another hook has
    claimed it; _UNREAD when this hook could not make its claim, or could not read the marker (both left as they
    are)."""
    if not path:
        return _UNREAD
    # One hook takes it: the one that creates `<marker>.claim` exclusively; a second plugin copy's hook
    # finds the claim, or later no marker. Measured: on Windows, renaming the marker as the claim fails for every
    # thread now and then.
    claim = path + ".claim"
    try:
        if not pathgate.create_new(claim):
            return None
    except OSError:  # also a claim just being deleted (Windows): its hook has most often deleted `also` before
        return _UNREAD
    try:
        try:
            text = pathgate.read_text(path, MARKER_LIMIT, errors="strict")
        except (OSError, ValueError):
            return _UNREAD  # no marker (taken before this claim), or one that cannot be read
        try:
            if also:
                pathgate.remove(also)  # the other copy first: a hook that then finds no spare copy finds no marker
        except OSError:
            pass
        try:
            pathgate.remove(path)
        except OSError:
            return None
    finally:
        try:
            pathgate.remove(claim)
        except OSError:
            pass
    try:
        action = json.loads(text).get("action")
    except (ValueError, AttributeError):
        return None
    from .classify import EXCEPTION_KINDS
    # Only a host exception's kind: the marker sits in a folder the agent's tools can reach.
    return action if action in EXCEPTION_KINDS else None
