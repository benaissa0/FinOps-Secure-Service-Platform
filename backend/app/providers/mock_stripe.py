"""Mock Stripe: same HMAC webhook verification path as real (C5). t=timestamp.v1=HMAC-SHA256."""
import hashlib
import hmac
import json
import time

from app.config import get_settings
from app.providers.stripe_client import StripeProvider


class MockStripe(StripeProvider):
    name = "mock"

    def create_checkout_session(self, *, idem_key: str, fee_eur_cents: int, session_id: str,
                                application_id: str, success_url: str, cancel_url: str) -> dict:
        sid = "cs_mock_" + hashlib.sha256(idem_key.encode()).hexdigest()[:16]
        return {
            "id": sid,
            "url": f"/mock-checkout/{session_id}?app={application_id}&fee_eur_cents={fee_eur_cents}",
            "idem_key": idem_key,
        }

    # --- shared signature scheme with the real client ---
    @staticmethod
    def _secret() -> str:
        return get_settings().mock_webhook_secret

    def sign_webhook_payload(self, payload: str, ts: int | None = None) -> str:
        ts = int(ts if ts is not None else time.time())
        mac = hmac.new(self._secret().encode(), f"{ts}.{payload}".encode(), hashlib.sha256).hexdigest()
        return f"t={ts},v1={mac}"

    def verify_webhook(self, payload: str, signature: str, tolerance_s: int = 300) -> dict:
        parts = dict(p.split("=", 1) for p in signature.split(",") if "=" in p)
        ts, mac = parts.get("t"), parts.get("v1")
        if not ts or not mac:
            raise ValueError("BAD_SIGNATURE")
        expected = hmac.new(self._secret().encode(), f"{ts}.{payload}".encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, mac):
            raise ValueError("BAD_SIGNATURE")
        if abs(time.time() - int(ts)) > tolerance_s:
            raise ValueError("STALE_SIGNATURE")
        return json.loads(payload)
