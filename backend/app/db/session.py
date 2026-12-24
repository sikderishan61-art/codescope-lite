"""Database engine and session management."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    connect_args: dict[str, bool] = {}
    if settings.is_sqlite:
        connect_args["check_same_thread"] = False
        database = make_url(settings.database_url).database
        if database and database != ":memory:":
            Path(database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True)
    if settings.is_sqlite:
        configure_sqlite(engine)
    return engine


def configure_sqlite(engine: Engine) -> None:
    """Enable foreign keys (cascade deletes) and WAL so the background worker and API can overlap."""

    @event.listens_for(engine, "connect")
    def _pragmas(dbapi_connection, _record) -> None:  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        if str(engine.url.database) not in ("", ":memory:", "None"):
            cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()


def init_db(engine: Engine) -> None:
    from app.db import models  # noqa: F401 - registers tables on Base.metadata
    from app.db.base import Base

    Base.metadata.create_all(engine)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def session_factory() -> sessionmaker[Session]:
    """FastAPI dependency exposing the factory (used by background work). Overridable in tests."""
    return get_session_factory()


def get_session() -> Iterator[Session]:
    """FastAPI dependency yielding a request-scoped session."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
