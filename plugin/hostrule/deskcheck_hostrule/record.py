"""The fleet readiness record: its existence decides, its content only says whether the fleet is healthy.

The path is one constant with no override: not from configuration, flags or the agent's environment. Tests point
`read()` at a scratch file, or run the hook with `ProgramData` redirected; none writes the real one."""
import json
import os

RECORD_PATH = r"%ProgramData%\Deskcheck\fleet-readiness.json"
READ_LIMIT = 64 * 1024  # a bound on a file the hook reads on every matching call

ABSENT = "absent"
HEALTHY = "healthy"
NOT_HEALTHY = "not healthy"
UNREADABLE = "unreadable"


def record_path():
    """The record's path on this machine."""
    return os.path.expandvars(RECORD_PATH)


def read(path=None):
    """ABSENT, HEALTHY, NOT_HEALTHY or UNREADABLE. Present but unreadable counts as a fleet that is not healthy, and
    is told apart only for the reason text."""
    path = path or record_path()
    if not os.path.lexists(path):
        return ABSENT
    try:
        with open(path, "rb") as f:
            data = f.read(READ_LIMIT + 1)
        if len(data) > READ_LIMIT:
            return UNREADABLE
        value = json.loads(data.decode("utf-8-sig"))
    except (OSError, ValueError):  # UnicodeDecodeError and JSONDecodeError are ValueErrors
        return UNREADABLE
    if not isinstance(value, dict):
        return UNREADABLE
    return HEALTHY if value.get("healthy") is True else NOT_HEALTHY
