from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


def export_alerts(alerts: list[dict[str, Any]]) -> dict[str, Any]:
    """Send normalized security alerts to an explicitly configured AiSOC endpoint.

    No endpoint means no pretend delivery. The caller can retry the same payload
    because alert ids are stable in the event payload.
    """
    url = os.getenv("AISOC_ALERT_URL")
    if not url:
        return {"status": "not_configured", "sent": 0}
    payload = json.dumps({"source": "microcredit", "alerts": alerts}).encode("utf-8")
    request = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return {"status": "sent", "sent": len(alerts), "http_status": response.status}
    except (urllib.error.URLError, TimeoutError) as exc:
        return {"status": "unavailable", "sent": 0, "reason": type(exc).__name__}
