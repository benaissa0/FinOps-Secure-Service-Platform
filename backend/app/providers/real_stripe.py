"""Real Stripe client (P6; only used when PAYMENT_MODE=stripe). Never holds live keys in test/dev."""
import json
import time

import stripe

from app.config import get_settings
from app.providers.stripe_client import StripeProvider


class RealStripe(StripeProvider):
    name = "stripe"

    def __init__(self) -> None:
        s = get_settings()
        if s.stripe_api_key.startswith("sk_live_"):
            raise RuntimeError("sk_live refused")
        stripe.api_key = s.stripe_api_key
        self._secret = s.stripe_webhook_secret

    def create_checkout_session(self, *, idem_key: str, fee_eur_cents: int, session_id: str,
                                application_id: str, success_url: str, cancel_url: str) -> dict:
        sess = stripe.checkout.Session.create(
            mode="payment",
            line_items=[{
                "price_data": {
                    "currency": "eur",
                    "unit_amount": fee_eur_cents,
                    "product_data": {"name": "Frais de dossier (simulation)"},
                },
                "quantity": 1,
            }],
            metadata={"session_id": session_id, "application_id": application_id},
            success_url=success_url, cancel_url=cancel_url,
            idempotency_key=idem_key,
        )
        return {"id": sess.id, "url": sess.url, "idem_key": idem_key}

    def sign_webhook_payload(self, payload: str, ts: int | None = None) -> None:
        raise NotImplementedError("real signatures come from Stripe")

    def verify_webhook(self, payload: str, signature: str, tolerance_s: int = 300) -> dict:
        event = stripe.Webhook.construct_event(payload, signature, self._secret,
                                               tolerance=tolerance_s)
        return json.loads(str(event))
