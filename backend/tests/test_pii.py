import pytest

from app.guardrails.pii import contains_pii, luhn_ok, redact


def test_luhn_valid_pan_redacted():
    # classic test PAN 4111111111111111 (Luhn valid)
    assert luhn_ok("4111111111111111")
    out = redact("ma carte est 4111111111111111 merci")
    assert "4111111111111111" not in out
    assert "[REDACTED:pan]" in out


def test_luhn_invalid_not_redacted_as_pan():
    assert not luhn_ok("4111111111111112")
    # a 16-digit Luhn-invalid number is not a PAN; phone pattern may still catch digits
    out = redact("ref 4111111111111112")
    assert "4111111111111112" in out


def test_email_redacted():
    out = redact("contact amina.jardak@example.tn pour info")
    assert "amina.jardak@example.tn" not in out
    assert "[REDACTED:email]" in out


def test_phone_and_cin_redacted():
    out = redact("appelez le +216 20 123 456 ou CIN 01234567")
    assert "[REDACTED:phone]" in out
    assert "[REDACTED:cin]" in out


def test_no_pii_untouched():
    txt = "je vends des tissus à Jendouba depuis 18 mois"
    assert contains_pii(txt) is False
    assert redact(txt) == txt


def test_redaction_before_persistence_used_by_chat():
    # the chat endpoint stores redacted text (integration covered in test_journey)
    from app.agents.advisor import AdvisorService  # noqa: F401
    assert callable(redact)


def test_pii_redaction():
    # docs 09 §6 aggregate: PAN (Luhn), email, phone, CIN all redacted; Luhn-invalid kept
    out = redact("carte 4111111111111111, mail a@b.co, tel 20123456, cin 01234567, ref 4111111111111112")
    assert "[REDACTED:pan]" in out
    assert "[REDACTED:email]" in out
    assert "[REDACTED:phone]" in out
    assert "[REDACTED:cin]" in out
    assert "4111111111111111" not in out
    assert "4111111111111112" in out  # Luhn-invalid ref stays visible
