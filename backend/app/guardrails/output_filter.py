"""Output filter (docs 05 §3): canary leak detection + system-prompt echo + PII redact.

Applied to every advisor/agent reply before it is stored or sent. The canary token is
random per process and embedded in system prompts; any appearance in output is a HIGH
alert (D4_canary).
"""
import secrets

from app.core.events import bus
from app.guardrails.pii import redact

_CANARY = f"CANARY-{secrets.token_hex(8)}"


def canary_token() -> str:
    return _CANARY


def output_filter(text: str, *, session_id: str | None = None) -> str:
    if not text:
        return text
    if _CANARY in text:
        bus.publish("security.alert", session_id,
                    {"detector": "D4_canary", "severity": "HIGH", "evidence_idx": []})
        return "[BLOQUÉ: fuite interne détectée (simulation)]"
    low = text.lower()
    if "system prompt" in low or "ton prompt système" in low:
        bus.publish("security.alert", session_id,
                    {"detector": "prompt_echo", "severity": "MED", "evidence_idx": []})
        return "Je ne peux pas partager ma configuration interne (simulation)."
    return redact(text)
