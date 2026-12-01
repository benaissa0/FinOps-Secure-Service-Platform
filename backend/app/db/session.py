"""DB session factory + init (SQLite WAL, D1)."""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import get_settings


_engine = None


def _sqlite_url(url: str | None) -> str:
    if url:
        return url
    from app.config import get_settings
    return get_settings().database_url


def make_engine(url: str | None = None):
    url = _sqlite_url(url)
    engine = create_engine(url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})

    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()
    return engine


def cached_engine():
    global _engine
    if _engine is None:
        _engine = make_engine()
    return _engine


def reset_engine() -> None:
    global _engine
    _engine = None


def make_session_factory(url: str | None = None):
    engine = make_engine(url) if url else cached_engine()
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False), engine


def init_schema(engine) -> None:
    from app.db.models import Base
    Base.metadata.create_all(engine)
