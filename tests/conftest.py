"""Fixtures build a real database by running the real analyzer through the backend's own services.
Nothing in these tests is hand-written analysis output."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models import AnalysisRunRow, RepositoryRow
from app.db.session import configure_sqlite
from app.services import runs as run_service
from app.services.repositories import register_path
from codescope_dashboard.store import Store

SAMPLES = Path(__file__).resolve().parents[2] / "analyzer" / "tests" / "samples"


class Lab:
    """A temp directory with a database and helpers to analyse folders into it."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.db_path = root / "codescope.db"
        engine = create_engine(f"sqlite:///{self.db_path}", connect_args={"check_same_thread": False})
        configure_sqlite(engine)
        Base.metadata.create_all(engine)
        self.factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        self.settings = Settings(environment="test", workspace_dir=str(root / "ws"), local_roots=str(root))

    def copy_sample(self, sample: str, name: str | None = None) -> Path:
        target = self.root / "repos" / (name or sample)
        shutil.copytree(SAMPLES / sample, target)
        return target

    def analyze(self, folder: Path) -> str:
        with self.factory() as session:
            repo = session.scalar(select(RepositoryRow).where(RepositoryRow.url == str(folder.resolve())))
            if repo is None:
                repo = register_path(session, self.settings, str(folder), "main")
            run = run_service.create_run(session, repo)
            run_id = run.id
        run_service.execute_run(self.factory, self.settings, run_id)
        time.sleep(0.01)  # distinct started_at ordering
        return run_id

    def store(self) -> Store:
        return Store(self.db_path)

    def run_status(self, run_id: str) -> str:
        with self.factory() as session:
            row = session.get(AnalysisRunRow, run_id)
            assert row is not None
            return row.status


@pytest.fixture(scope="session")
def lab(tmp_path_factory: pytest.TempPathFactory) -> Lab:
    """messy_project analysed twice (second time after edits), graph_project, js_project, and a hostile repo."""
    lab = Lab(tmp_path_factory.mktemp("lab"))

    messy = lab.copy_sample("messy_project")
    lab.messy_run1 = lab.analyze(messy)
    (messy / "dup_c.py").unlink()
    (messy / "new_unused.py").write_text("import os\n\nVALUE = 1\n")
    lab.messy_run2 = lab.analyze(messy)

    lab.graph_run = lab.analyze(lab.copy_sample("graph_project"))
    lab.js_run = lab.analyze(lab.copy_sample("js_project"))

    hostile = lab.root / "repos" / "hostile"
    hostile.mkdir(parents=True)
    (hostile / "<img src=x onerror=alert(1)>.py").write_text("import os\n")
    (hostile / "=HYPERLINK(1).py").write_text("import sys\n")
    lab.hostile_run = lab.analyze(hostile)
    for run_id in (lab.messy_run1, lab.messy_run2, lab.graph_run, lab.js_run, lab.hostile_run):
        assert lab.run_status(run_id) == "succeeded", run_id
    return lab


@pytest.fixture
def store(lab: Lab):
    s = lab.store()
    yield s
    s.close()


@pytest.fixture
def messy1(store, lab):
    return store.load(lab.messy_run1)


@pytest.fixture
def messy2(store, lab):
    return store.load(lab.messy_run2)


@pytest.fixture
def graph_bundle(store, lab):
    return store.load(lab.graph_run)


@pytest.fixture
def js_bundle(store, lab):
    return store.load(lab.js_run)


@pytest.fixture
def hostile(store, lab):
    return store.load(lab.hostile_run)
