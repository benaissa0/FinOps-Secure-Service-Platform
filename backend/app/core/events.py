"""Event envelope v1 + schema registry (docs 03 §3, C8/C10).

Registered types are dotted-lowercase; payload validated at publish time.
seq: monotonic per session; gseq: global for WS stream.
"""
import threading
from collections import defaultdict
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, ValidationError

from app.core.clock import iso_ts
from app.core.state import Envelope

EVENT_TYPES = {
    "session.created": dict,
    "message.user": dict,
    "message.assistant": dict,
    "intent.detected": dict,
    "profile.updated": dict,
    "quote.issued": dict,
    "application.submitted": dict,
    "eligibility.completed": dict,
    "risk.decided": dict,
    "gate.requested": dict,
    "gate.resolved": dict,
    "payment.session_created": dict,
    "payment.succeeded": dict,
    "payment.failed": dict,
    "payment.pending_timeout": dict,
    "loan.disbursed_sim": dict,
    "kpi.updated": dict,
    "forecast.updated": dict,
    "recommendation.created": dict,
    "security.alert": dict,
    "containment.applied": dict,
    "admin.verdict": dict,
    "audit.head": dict,
    "error.raised": dict,
    "system.degraded": dict,
}


class EventBus:
    """In-process pub/sub with per-session seq and global gseq (WS stream)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._seq: dict[str, int] = defaultdict(int)
        self._gseq = 0
        self._buffer: list[Envelope] = []  # replay store (in-memory; dev scale)
        self._subscribers: list = []

    def publish(self, type_: str, session_id: str | None, payload: dict) -> Envelope:
        if type_ not in EVENT_TYPES:
            raise ValueError(f"UNREGISTERED_EVENT_TYPE:{type_}")
        if not isinstance(payload, dict):
            raise ValueError("PAYLOAD_MUST_BE_DICT")
        with self._lock:
            self._gseq += 1
            gseq = self._gseq
            seq = 0
            if session_id:
                self._seq[session_id] += 1
                seq = self._seq[session_id]
            env = Envelope(
                v=1, seq=seq, ts=datetime.now(timezone.utc), type=type_,
                session_id=session_id, payload=payload,
            )
            env.payload = dict(payload)
            self._buffer.append(env)
        for sub in list(self._subscribers):
            try:
                sub(env, gseq)
            except Exception:
                pass
        return env

    def subscribe(self, callback) -> None:
        self._subscribers.append(callback)

    def unsubscribe(self, callback) -> None:
        if callback in self._subscribers:
            self._subscribers.remove(callback)

    def since(self, gseq: int, session_id: str | None = None, limit: int = 500) -> list[tuple[Envelope, int]]:
        with self._lock:
            items = [(e, i + 1) for i, e in enumerate(self._buffer)]
            out = [x for x in items if x[1] > gseq]
            if session_id:
                out = [x for x in out if x[0].session_id == session_id]
            return out[-limit:]

    def head(self) -> tuple[int, int]:
        with self._lock:
            return self._gseq, len(self._buffer)


bus = EventBus()
