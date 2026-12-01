"""Bridge Backend-1 events to the microcredit security sidecar."""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from typing import Any

from app.config import get_settings


def _load(name: str, filename: str):
    bundled_root = Path(__file__).resolve().parents[1] / "integrations" / "microcredit"
    configured_root = Path(get_settings().microcredit_root) / "backend" / "app" / "integrations"
    root = bundled_root / filename if (bundled_root / filename).is_file() else configured_root / filename
    spec = importlib.util.spec_from_file_location(name, root)
    if spec is None or spec.loader is None:
        raise ImportError(f"microcredit integration unavailable: {root}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class MicrocreditSecurityBridge:
    """Loads the existing microcredit monitor without duplicating its policy."""

    def __init__(self) -> None:
        settings = get_settings()
        for key, value in {
            "BMO_ROOT": settings.bmo_root,
            "AISOC_ALERT_URL": settings.aisoc_alert_url,
            "AUDIT_DIR": settings.audit_dir,
            "SECURITY_STANDBY_INTERVAL_SECONDS": str(settings.security_standby_interval_seconds),
            "QUARANTINE_TTL_SECONDS": str(settings.quarantine_ttl_seconds),
        }.items():
            if value:
                os.environ.setdefault(key, value)
        monitor_module = _load("microcredit_security_monitor", "security_monitor.py")
        bmo_module = _load("microcredit_bmo_adapter", "bmo_adapter.py")
        control_module = _load("microcredit_control_plane", "control_plane.py")
        self.monitor = monitor_module.SecurityMonitor()
        self.Target = monitor_module.Target
        self.run_scan = bmo_module.run_scan
        self.scanner_root = bmo_module.scanner_root
        self.QuarantineController = control_module.QuarantineController
        self.EncryptedAuditWriter = control_module.EncryptedAuditWriter
        self.audit_dir = get_settings().audit_dir

    def observe_event(self, event_type: str, session_id: str | None, payload: dict[str, Any]) -> list[dict[str, Any]]:
        body = str({"event": event_type, "session_id": session_id, "payload": payload}).encode()
        return self.monitor.observe(traffic_id=f"event_{event_type}_{session_id or 'system'}", method="EVENT", path=f"/events/{event_type}", body=body, status_code=200, started_at=0.0, target_id=session_id, direction="backend-event")

    def register_target(self, data: dict[str, Any]) -> dict[str, Any]:
        target = self.monitor.register_target(self.Target(**data))
        return target.__dict__

    def scan(self, target_id: str) -> dict[str, Any]:
        target = self.monitor.targets.get(target_id)
        if target is None or not target.enabled or not target.scan_enabled:
            raise KeyError("scan_target_not_available")
        return {"target_id": target_id, **self.run_scan(target=target.url, api_type=target.api_type, bmo_root=self.scanner_root())}

    def snapshot(self) -> dict[str, Any]:
        return self.monitor.snapshot()
