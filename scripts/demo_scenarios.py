"""make e2e -> scripts/demo_scenarios.py --check (docs 08 s3, doc 09 P7 gate).
Runs the five scenarios through the REAL pipeline (fresh temp DB + seed), asserts
outcomes offline, exits non-zero on failure. Mock mode, zero keys, synthetic only.
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

DB = "./demo_e2e.db"


def _fresh_app():
    for suf in ("", "-wal", "-shm"):
        if os.path.exists(DB + suf):
            os.remove(DB + suf)
    os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
    from importlib import reload
    import app.config as cfg
    reload(cfg)
    import app.db.session as dbs
    reload(dbs)
    from app.main import app as fastapi_app
    return fastapi_app


async def main_async() -> int:
    app = _fresh_app()
    from httpx import ASGITransport, AsyncClient
    from app.db.session import init_schema, make_session_factory
    SessionLocal, engine = make_session_factory()
    init_schema(engine)
    db = SessionLocal()
    try:
        from app.db.seed import run_full_seed
        run_full_seed(db)  # history + customers so Strategy A1 can fire
    finally:
        db.close()
    failed = []
    results = {}
    async with AsyncClient(transport=ASGITransport(app=app),
                           base_url="http://test") as client:
        from app.demo.scenarios import SCENARIOS, run_all
        allres = await run_all(client)
        results = allres
    for name in SCENARIOS:
        ok = results.get(name, {}).get("ok", False)
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: "
              f"{ {k: v for k, v in results.get(name, {}).items() if k != 'ok'} }")
        if not ok:
            failed.append(name)
    engine.dispose()
    if failed:
        print("E2E FAILED:", failed)
        return 1
    print("E2E OK — 5/5 scenarios (offline, mock mode)")
    return 0


def main() -> None:
    rc = asyncio.run(main_async())
    for suf in ("", "-wal", "-shm"):
        if os.path.exists(DB + suf):
            os.remove(DB + suf)
    sys.exit(rc)


if __name__ == "__main__":
    main()
