"""The fleet readiness record: its existence decides, its content only says whether the fleet is healthy.

The path is worked out in one place, pathgate.readiness_record() (%ProgramData%\\Deskcheck\\fleet-readiness.json, the
Journal's fast path asks the same function), with no override: not from configuration, flags or the agent's
environment. Tests point `read()` at a scratch file, or run the hook with `ProgramData` redirected; none writes the
real one."""
import json

from . import pathgate

# The record's place as the docs name it, for text only (the path itself: pathgate.readiness_record()).
RECORD_PATH = "%%ProgramData%%\\%s\\%s" % (pathgate.MACHINE_FOLDER, pathgate.READINESS_RECORD)
READ_LIMIT = 64 * 1024  # a bound on a file the hook reads on every matching call

ABSENT = "absent"
HEALTHY = "healthy"
NOT_HEALTHY = "not healthy"
UNREADABLE = "unreadable"


def record_path():
    """The record's path on this machine (pathgate.readiness_record), or None where there is no ProgramData: then
    there is no record (read() says ABSENT). RECORD_PATH is never read or compared."""
    return pathgate.readiness_record()


def read(path=None):
    """ABSENT, HEALTHY, NOT_HEALTHY or UNREADABLE. Present but unreadable counts as a fleet that is not healthy, and
    is told apart only for the reason text."""
    path = path or record_path()
    if not pathgate.has_readiness_record(path):
        return ABSENT
    try:
        value = json.loads(pathgate.read_bytes(path, READ_LIMIT).decode("utf-8-sig"))
    except (OSError, ValueError):  # UnicodeDecodeError and JSONDecodeError are ValueErrors
        return UNREADABLE
    if not isinstance(value, dict):
        return UNREADABLE
    return HEALTHY if value.get("healthy") is True else NOT_HEALTHY
