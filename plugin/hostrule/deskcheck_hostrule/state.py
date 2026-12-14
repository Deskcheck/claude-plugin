"""The host rule's session state: `<temp>/deskcheck-hostrule/<session_id>/` with `notice`, `app.json` and the
exception markers `ask-<tool_use_id>.json`.

Losing the state costs a repeated notice or a toml read again, never an exception: a failed write is ignored. A
session_id that is no plain folder name keeps no state at all (deskcheck_hostrule.session_dir)."""
import json
import os
import re
from datetime import datetime

from . import app_overrides, find_toml, marker_path, read_cache, session_dir, toml_key

NOTICE = "notice"
APP = "app.json"


def _write(folder, name, text):
    try:
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    except OSError:
        pass


def app(data):
    """(exe, process) of the nearest deskcheck.toml's [app] table, each None when unset; (None, None) without a toml;
    then the environment's overrides (app_overrides). The toml is read with tomllib only on a cache miss, then cached
    in the session's app.json under its time and size; the overrides are applied on every call, never cached."""
    key = toml_key(find_toml(data.get("cwd")))
    if key is None:
        return app_overrides(None, None)
    folder = session_dir(data)
    cached = read_cache(folder, key) if folder else None
    if cached is not None:
        return app_overrides(*cached)
    import tomllib
    with open(key[0], "rb") as f:
        table = tomllib.load(f).get("app") or {}
    exe, process = (v if isinstance(v, str) else None for v in (table.get("exe"), table.get("process")))
    exe = re.split(r"[\\/]", exe)[-1] if exe else exe  # the classifier reads the file name only
    if folder:
        _write(folder, APP, json.dumps({"toml": key[0], "mtime": key[1], "size": key[2], "exe": exe,
                                        "process": process}))
    return app_overrides(exe, process)


def noticed(data):
    """True once the session has shown A1."""
    folder = session_dir(data)
    return bool(folder) and os.path.exists(os.path.join(folder, NOTICE))


def mark_noticed(data):
    folder = session_dir(data)
    if folder:
        _write(folder, NOTICE, "")


def write_marker(data, action):
    """With an `ask`: the call's exception marker, the action and the time asked."""
    path = marker_path(data)
    if path:
        asked_at = datetime.now().astimezone().isoformat(timespec="seconds")
        _write(os.path.dirname(path), os.path.basename(path), json.dumps({"action": action, "asked_at": asked_at}))


def take_marker(data):
    """The action of the call's exception marker, which is deleted; None without a marker or with one that cannot be
    read. A declined call runs no PostToolUse, so its marker stays until the session folder is cleaned up."""
    path = marker_path(data)
    if not path:
        return None
    # One hook takes it: the one that creates `<marker>.claim` exclusively; a second plugin copy's hook
    # finds the claim, or later no marker. Measured: on Windows, renaming the marker as the claim fails for every
    # thread now and then.
    claim = path + ".claim"
    try:
        os.close(os.open(claim, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except OSError:
        return None
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        os.remove(path)
    except OSError:
        return None  # no marker (taken before this claim), or one that cannot be read
    finally:
        try:
            os.remove(claim)
        except OSError:
            pass
    try:
        action = json.loads(text).get("action")
    except (ValueError, AttributeError):
        return None
    return action if isinstance(action, str) else None
