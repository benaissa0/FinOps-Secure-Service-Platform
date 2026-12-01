"""Stripe provider interface: mock is first-class and shares the verification path (C5)."""
from abc import ABC, abstractmethod


class StripeProvider(ABC):
    @abstractmethod
    def create_checkout_session(self, *, idem_key: str, fee_eur_cents: int, session_id: str,
                                application_id: str, success_url: str, cancel_url: str) -> dict:
        """Returns {id, url}."""

    @abstractmethod
    def sign_webhook_payload(self, payload: str, ts: int | None = None) -> str:
        """Produce a Stripe-Signature header for a payload (mock + real share the scheme)."""

    @abstractmethod
    def verify_webhook(self, payload: str, signature: str, tolerance_s: int = 300) -> dict:
        """Verify HMAC signature + freshness; raise on failure. Returns parsed event."""


def get_stripe():
    from app.config import get_settings
    s = get_settings()
    if s.payment_mode == "stripe":
        from app.providers.stripe_client import RealStripe
        return RealStripe()
    from app.providers.mock_stripe import MockStripe
    return MockStripe()
