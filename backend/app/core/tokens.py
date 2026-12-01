"""Session capability tokens: HMAC-signed, bound to session_id, TTL 30 min, revocable."""
import hashlib
import hmac
import time

from app.config import get_settings
from app.core.clock import clock
from app.core.errors import AuthError

TTL_S = 1800


def _mac(session_id: str, exp: float) -> str:
    secret = get_settings().session_secret
    msg = f"{session_id}|{exp}".encode()
    return hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()


def issue_token(session_id: str) -> str:
    exp = clock.time() + TTL_S
    return f"{session_id}.{int(exp)}.{_mac(session_id, int(exp))}"


def verify_token(token: str, session_id: str | None = None, revoked_check=None) -> str:
    """Returns session_id; raises AuthError. revoked_check(sid)->bool for revocation."""
    try:
        sid, exp_s, mac = token.split(".", 2)
        exp = int(exp_s)
    except ValueError:
        raise AuthError("MALFORMED_TOKEN")
    if clock.time() > exp:
        raise AuthError("TOKEN_EXPIRED")
    if not hmac.compare_digest(_mac(sid, exp), mac):
        raise AuthError("BAD_TOKEN")
    if session_id is not None and sid != session_id:
        raise AuthError("TOKEN_SESSION_MISMATCH")
    if revoked_check and revoked_check(sid):
        raise AuthError("TOKEN_REVOKED")
    return sid


def constant_time_eq(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())
