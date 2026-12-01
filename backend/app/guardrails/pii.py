"""PII redaction (docs 05 §4, C7): PAN with Luhn, emails, phones, IBAN, CIN. Applied before
persistence, logging, events and audit hashing."""
import re

_PATTERNS = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("iban", re.compile(r"\bFR\d{2}[0-9A-Z]{23}\b|\bTN\d{2}[0-9A-Z]{23}\b|\b[A-Z]{2}\d{2}[ ]?(?:[ ]?[0-9A-Z]{4}){3,7}\b")),
    ("cin", re.compile(r"\b[01]\d{7}\b")),
    ("phone", re.compile(r"(?<![\d])(?:\+\d{1,3}[ .-]?)?(?:\d[ .-]?){7,12}\d(?![\d])")),
    ("pan", re.compile(r"\b(?:\d[ -]*?){13,19}\b")),
]


def luhn_ok(number: str) -> bool:
    digits = re.sub(r"\D", "", number)
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    parity = len(digits) % 2
    for i, ch in enumerate(digits):
        d = int(ch)
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def redact(text: str) -> str:
    if not text:
        return text
    out = text
    # PAN first with Luhn check (only redact card-shaped valid numbers)
    def _pan_sub(m):
        candidate = m.group(0)
        if luhn_ok(candidate):
            return "[REDACTED:pan]"
        return candidate
    out = _PATTERNS[4][1].sub(_pan_sub, out)
    for name, pat in _PATTERNS[:4]:
        out = pat.sub(f"[REDACTED:{name}]", out)
    return out


def contains_pii(text: str) -> bool:
    return redact(text) != (text or "")
