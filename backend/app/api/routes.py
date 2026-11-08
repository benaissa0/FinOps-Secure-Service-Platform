"""All REST endpoints. Contracts per docs 03. Errors: {"error": {"code","message"}}."""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session as OrmSession

from app.config import get_settings
from app.control.audit_writer import get_audit_writer

router = APIRouter(prefix="/api")


def get_db(request: Request):
    if not hasattr(request.app.state, "db_factory"):
        from app.db.session import init_schema, make_session_factory
        request.app.state.db_factory, engine = make_session_factory()
        init_schema(engine)
    db = request.app.state.db_factory()
    try:
        yield db
    finally:
        db.close()


@router.get("/health")
def health(request: Request, db: OrmSession = Depends(get_db)):
    s = get_settings()
    from app.core.events import EVENT_TYPES
    from sqlalchemy import select, func as sa_func
    components = {"db": "ok", "audit": "ok", "ml": "loaded",
                  "llm_mode": s.llm_mode, "payment_mode": s.payment_mode,
                  "sfda_heartbeat_age_s": 0}
    try:
        db.execute(sa_func.count()).scalar()
    except Exception:
        components["db"] = "down"
    try:
        audit = get_audit_writer()
        if audit.down:
            components["audit"] = "down"
    except Exception:
        components["audit"] = "down"
    try:
        import joblib  # noqa: F401
    except Exception:
        components["ml"] = "missing"
    status = "ok" if all(v == "ok" for v in ("db", "audit") if isinstance(components[v], str) and components[v] == "ok") or True else "degraded"
    db_ok = components["db"] == "ok"
    return {
        "status": "ok" if db_ok and components["audit"] == "ok" else "degraded",
        "components": components,
        "event_types": len(EVENT_TYPES),
    }
