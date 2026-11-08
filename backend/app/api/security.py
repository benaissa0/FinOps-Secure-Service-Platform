"""Backend-1 routes backed by the existing microcredit security monitor."""
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

from app.config import get_settings

router = APIRouter(prefix="/api/security", tags=["security"])


class TargetIn(BaseModel):
    target_id: str = Field(pattern=r"^[a-zA-Z0-9_-]{2,64}$")
    name: str = Field(min_length=2, max_length=120)
    kind: str = Field(pattern=r"^(service|agent)$")
    url: str
    api_type: str = "custom"
    enabled: bool = True
    scan_enabled: bool = True


def require_operator(authorization: str | None) -> None:
    expected = get_settings().operator_token
    token = authorization.removeprefix("Bearer ") if authorization else ""
    if not token or token != expected:
        raise HTTPException(401, "operator_auth_required")


def bridge(request: Request):
    item = getattr(request.app.state, "microcredit_security", None)
    if item is None:
        raise HTTPException(503, "microcredit_security_unavailable")
    return item


@router.post("/targets")
def register_target(body: TargetIn, request: Request, authorization: str | None = Header(default=None)):
    require_operator(authorization)
    try:
        return {"target": bridge(request).register_target(body.model_dump())}
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/targets")
def list_targets(request: Request, authorization: str | None = Header(default=None)):
    require_operator(authorization)
    return {"targets": bridge(request).snapshot()["targets"]}


@router.get("/flux")
def flux(request: Request, authorization: str | None = Header(default=None)):
    require_operator(authorization)
    return bridge(request).snapshot()


@router.post("/scan/{target_id}")
def scan_target(target_id: str, request: Request, authorization: str | None = Header(default=None)):
    require_operator(authorization)
    try:
        return bridge(request).scan(target_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(429, str(exc)) from exc
