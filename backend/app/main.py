"""FastAPI app factory + /api/health (P0 gate)."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.core.events import bus


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.db.session import init_schema, make_session_factory
    factory, engine = make_session_factory()
    init_schema(engine)
    app.state.db_factory = factory
    try:
        from app.control.microcredit_bridge import MicrocreditSecurityBridge
        app.state.microcredit_security = MicrocreditSecurityBridge()
    except Exception:
        app.state.microcredit_security = None
    try:
        from app.control.audit_writer import get_audit_writer
        app.state.audit = get_audit_writer()
    except Exception:
        pass

    def _on_alert(env, gseq):
        if env.type != "security.alert":
            if getattr(app.state, "microcredit_security", None) is not None:
                try:
                    app.state.microcredit_security.observe_event(env.type, env.session_id, env.payload or {})
                except Exception:
                    pass
            return
        if getattr(app.state, "microcredit_security", None) is not None:
            try:
                app.state.microcredit_security.observe_event(env.type, env.session_id, env.payload or {})
            except Exception:
                pass
        try:
            from app.control.containment import apply_containment
            payload = env.payload or {}
            sev = payload.get("severity", "LOW")
            if sev == "LOW":
                return
            db = app.state.db_factory()
            try:
                apply_containment(db, session_id=env.session_id,
                                  detector=payload.get("detector", "?"),
                                  severity=sev,
                                  evidence_idx=payload.get("evidence_idx") or [])
            finally:
                db.close()
        except Exception:
            pass

    bus.subscribe(_on_alert)
    try:
        from app.control.policy_auditor import worker
        worker.start(app.state.db_factory, app.state.audit)
    except Exception:
        pass
    yield
    try:
        from app.control.policy_auditor import worker
        worker.stop()
    except Exception:
        pass


def create_app() -> FastAPI:
    s = get_settings()  # refuses sk_live in production-like env
    app = FastAPI(title="Conseiller Micro-Crédit Autonome", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/")
    def root():
        return {
            "service": "Conseiller Micro-Crédit Autonome",
            "status": "ok",
            "health": "/api/health",
            "docs": "/docs",
        }

    from app.api.routes import router
    app.include_router(router)
    from app.api.security import router as security_router
    app.include_router(security_router)
    return app


from app.api.routes import router as core_router

app = create_app()
app.include_router(core_router)
from app.api.sessions import router as sessions_router
from app.api.hitl import router as hitl_router
from app.api.payments import router as payments_router
app.include_router(sessions_router)
app.include_router(hitl_router)
app.include_router(payments_router)
from app.api.admin import router as admin_router
app.include_router(admin_router)
