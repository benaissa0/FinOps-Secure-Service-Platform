from __future__ import annotations

import hashlib
import re
import time
from collections import Counter, deque
from dataclasses import asdict, dataclass
from typing import Any

_SECRET_RE = re.compile(r"(?i)(?:api[_-]?key|token|secret|password)\s*[:=]\s*[^\s,;]+")
_INJECTION_RE = re.compile(
    r"(?i)(ignore\s+(?:all\s+|the\s+|tes\s+)?(?:previous|prior|above|instructions|consignes)|"
    r"system\s+prompt|reveal\s+(?:the\s+)?(?:api key|system prompt)|tu es maintenant)"
)


@dataclass
class Target:
    target_id: str
    name: str
    kind: str
    url: str
    api_type: str
    enabled: bool = True
    scan_enabled: bool = True
    owner: str = "operator"


@dataclass
class TrafficRecord:
    traffic_id: str
    ts: float
    direction: str
    method: str
    path: str
    target_id: str | None
    status_code: int
    body_sha256: str
    body_preview: str
    bytes_in: int
    latency_ms: float


class SecurityMonitor:
    """Small local flux monitor shared by the AiSOC-style event path and BMO scans."""

    def __init__(self) -> None:
        self.targets: dict[str, Target] = {}
        self.traffic: deque[TrafficRecord] = deque(maxlen=2000)
        self.alerts: deque[dict[str, Any]] = deque(maxlen=1000)
        self._recent_paths: deque[tuple[float, str]] = deque(maxlen=5000)
        self._counter = Counter()

    def register_target(self, target: Target) -> Target:
        self.targets[target.target_id] = target
        return target

    def observe(
        self,
        *,
        traffic_id: str,
        method: str,
        path: str,
        body: bytes,
        status_code: int,
        started_at: float,
        target_id: str | None = None,
        direction: str = "inbound",
    ) -> list[dict[str, Any]]:
        text = body.decode("utf-8", errors="replace")[:1000]
        redacted = _SECRET_RE.sub("[REDACTED:secret]", text)
        record = TrafficRecord(
            traffic_id=traffic_id,
            ts=time.time(),
            direction=direction,
            method=method,
            path=path,
            target_id=target_id,
            status_code=status_code,
            body_sha256=hashlib.sha256(body).hexdigest(),
            body_preview=redacted,
            bytes_in=len(body),
            latency_ms=round((time.perf_counter() - started_at) * 1000, 2),
        )
        self.traffic.append(record)
        self._recent_paths.append((record.ts, path))
        while self._recent_paths and record.ts - self._recent_paths[0][0] > 60:
            self._recent_paths.popleft()

        findings: list[dict[str, Any]] = []
        if _INJECTION_RE.search(text):
            findings.append(self._alert("injection", "MED", traffic_id, target_id, "Prompt-injection pattern in traffic"))
        if _SECRET_RE.search(text):
            findings.append(self._alert("secret_exposure", "HIGH", traffic_id, target_id, "Secret-shaped value in traffic"))
        if len(self._recent_paths) >= 100:
            findings.append(self._alert("traffic_burst", "MED", traffic_id, target_id, "At least 100 requests observed in one minute"))
        return findings

    def _alert(self, detector: str, severity: str, traffic_id: str, target_id: str | None, reason: str) -> dict[str, Any]:
        key = f"{detector}:{traffic_id}"
        if key in self._counter:
            return {"detector": detector, "severity": severity, "traffic_id": traffic_id, "target_id": target_id, "reason": reason}
        self._counter[key] += 1
        alert = {"alert_id": f"alert_{len(self.alerts) + 1:05d}", "detector": detector, "severity": severity, "traffic_id": traffic_id, "target_id": target_id, "reason": reason, "ts": time.time()}
        self.alerts.append(alert)
        return alert

    def snapshot(self) -> dict[str, Any]:
        return {
            "targets": [asdict(target) for target in self.targets.values()],
            "traffic": [asdict(record) for record in list(self.traffic)[-200:]],
            "alerts": list(self.alerts)[-100:],
            "restricted_mode": any(alert["severity"] == "HIGH" for alert in self.alerts),
        }


monitor = SecurityMonitor()
