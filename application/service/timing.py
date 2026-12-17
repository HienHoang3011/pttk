"""One fixed ISO 8601 UTC format, so comparing the text compares the time."""

from datetime import datetime, timedelta, timezone

_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"


def utcNow() -> str:
    return datetime.now(timezone.utc).strftime(_FORMAT)


def shift(at: str, **delta: float) -> str:
    return (datetime.strptime(at, _FORMAT) + timedelta(**delta)).strftime(_FORMAT)
