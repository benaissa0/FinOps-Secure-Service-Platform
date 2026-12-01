"""CLI: make seed -> python -m scripts.seed (offline, mock mode, synthetic only)."""
from app.db.session import init_schema, make_session_factory
from app.db.seed import run_full_seed
from app.agents.analyst import train_forecast
from app.agents.strategy import run_strategy


def main() -> None:
    SessionLocal, engine = make_session_factory()
    init_schema(engine)
    db = SessionLocal()
    try:
        run_full_seed(db)
        train_forecast(db)
        run_strategy(db)
        print("seed ok")
    finally:
        db.close()


if __name__ == "__main__":
    main()
