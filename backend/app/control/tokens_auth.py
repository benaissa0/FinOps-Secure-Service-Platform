"""Shared auth helpers (docs 03 §1): admin vs operator tokens, constant-time compare."""
from fastapi import Header, HTTPException

from app.config import get_settings
from app.core.tokens import constant_time_eq


def _bearer(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401,
                            detail={"error": {"code": "NO_TOKEN",
                                              "message": "Token requis."}})
    return authorization.removeprefix("Bearer ").strip()


def admin_auth(authorization: str | None) -> None:
    s = get_settings()
    token = _bearer(authorization)
    if not constant_time_eq(token, s.admin_token):
        raise HTTPException(status_code=403,
                            detail={"error": {"code": "ADMIN_REQUIRED",
                                              "message": "Jeton administrateur requis."}})


def operator_auth(authorization: str | None, allow_admin: bool = False) -> None:
    s = get_settings()
    token = _bearer(authorization)
    if constant_time_eq(token, s.operator_token):
        return
    if allow_admin and constant_time_eq(token, s.admin_token):
        return
    raise HTTPException(status_code=403,
                        detail={"error": {"code": "FORBIDDEN",
                                          "message": "Opérateur requis."}})
