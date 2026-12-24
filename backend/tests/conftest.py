"""Shared fixtures.

The environment is pointed at a throw-away directory *before* the application is imported, so that
running the tests never creates or touches the developer's real database (`backend/data/codescope.db`).
"""

from __future__ import annotations

import atexit
import os
import shutil
import tempfile

_SCRATCH = tempfile.mkdtemp(prefix="codescope-tests-")
atexit.register(shutil.rmtree, _SCRATCH, ignore_errors=True)
os.environ["CODESCOPE_DATABASE_URL"] = f"sqlite:///{_SCRATCH}/default.db"
os.environ["CODESCOPE_WORKSPACE_DIR"] = f"{_SCRATCH}/workspaces"

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import configure_sqlite, get_session, session_factory
from app.main import create_app


@pytest.fixture
def db_factory() -> sessionmaker[Session]:
    from app.db import models  # noqa: F401

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    configure_sqlite(engine)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(environment="test", workspace_dir=str(tmp_path / "workspaces"),
                    local_roots=str(tmp_path), max_upload_mb=1)


@pytest.fixture
def client(db_factory: sessionmaker[Session], settings: Settings) -> Iterator[TestClient]:
    def override() -> Iterator[Session]:
        with db_factory() as session:
            yield session

    app = create_app(db_factory)
    app.dependency_overrides[get_session] = override
    app.dependency_overrides[session_factory] = lambda: db_factory
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as test_client:
        yield test_client
