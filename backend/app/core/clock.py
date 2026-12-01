"""Injectable clock and ID generation (docs 04: determinism)."""
import secrets
import time
from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_aware(dt: datetime | None) -> datetime | None:
    """Normalize DB-loaded datetimes (SQLite returns naive UTC) to tz-aware UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def iso_ts() -> str:
    return utcnow().isoformat().replace("+00:00", "Z")


class _Clock:
    """Monotonic-ish wall clock that tests can freeze/shift."""

    def __init__(self) -> None:
        self._offset = 0.0

    def now(self) -> datetime:
        return datetime.fromtimestamp(time.time() + self._offset, tz=timezone.utc)

    def time(self) -> float:
        return time.time() + self._offset

    def shift(self, seconds: float) -> None:
        self._offset += seconds

    def reset(self) -> None:
        self._offset = 0.0


clock = _Clock()


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(6)}"


def new_session_id() -> str:
    return new_id("sess")


def new_application_id() -> str:
    return new_id("app")


def new_gate_id() -> str:
    return new_id("gate")


def new_incident_id() -> str:
    return new_id("inc")


def new_event_id() -> str:
    return new_id("evt")
