"""Read-only access to the SQLite database written by the CodeScope backend.

The connection is opened with `mode=ro`, so the dashboard cannot change or corrupt saved analyses.
JSON columns are decoded here; nothing is computed or filled in.
"""

from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

DEFAULT_DB = Path(__file__).resolve().parents[3] / "backend" / "data" / "codescope.db"
REQUIRED_TABLES = ("repositories", "analysis_runs", "file_metrics", "function_metrics", "findings")


class StoreError(Exception):
    """The database cannot be used. The message is safe to show to the user."""


def resolve_db_path(url: str | None = None) -> Path:
    """Path from CODESCOPE_DATABASE_URL (sqlite:///relative or sqlite:////absolute) or the default."""
    url = url if url is not None else os.environ.get("CODESCOPE_DATABASE_URL")
    if not url:
        return DEFAULT_DB
    if not url.startswith("sqlite:///"):
        raise StoreError("Only SQLite databases are supported (CODESCOPE_DATABASE_URL=sqlite:///...).")
    raw = url[len("sqlite:///"):]
    if raw in ("", ":memory:"):
        raise StoreError("An in-memory database cannot be shared with the dashboard.")
    return Path(raw)


@dataclass(slots=True)
class RunBundle:
    """Everything saved for one analysis run."""

    repository: dict[str, Any]
    run: dict[str, Any]
    files: pd.DataFrame
    functions: pd.DataFrame
    classes: pd.DataFrame
    findings: pd.DataFrame
    graph: dict[str, Any] | None  # None = not collected for this run
    categories: list[dict[str, Any]] = field(default_factory=list)

    @property
    def run_id(self) -> str:
        return str(self.run["id"])


def _json(value: Any, default: Any) -> Any:
    if value is None or value == "":
        return default
    if isinstance(value, (list, dict)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


class Store:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        if not self.path.is_file():
            raise StoreError(
                f"No database at {self.path}. Analyse a repository first (web UI, or "
                "`python -m app.cli analyze PATH` in backend/), or set CODESCOPE_DATABASE_URL."
            )
        try:
            self._conn = sqlite3.connect(f"file:{self.path.resolve().as_posix()}?mode=ro", uri=True)
            self._conn.row_factory = sqlite3.Row
            tables = {r[0] for r in self._conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        except sqlite3.Error as exc:
            raise StoreError(f"The database could not be opened read-only: {exc}") from exc
        missing = [t for t in REQUIRED_TABLES if t not in tables]
        if missing:
            raise StoreError(
                f"{self.path} is not a CodeScope database (missing tables: {', '.join(missing)})."
            )
        self._has_graph = "import_graphs" in tables

    def close(self) -> None:
        self._conn.close()

    # ------------------------------------------------------------------ queries
    def repositories(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            """SELECT r.*, (SELECT COUNT(*) FROM analysis_runs a WHERE a.repository_id = r.id) AS run_count,
                      (SELECT COUNT(*) FROM analysis_runs a WHERE a.repository_id = r.id
                         AND a.status = 'succeeded') AS succeeded_count
               FROM repositories r ORDER BY r.name"""
        ).fetchall()
        return [dict(r) for r in rows]

    def runs(self, repository_id: str) -> list[dict[str, Any]]:
        """All runs of one repository, newest first, with JSON columns decoded."""
        rows = self._conn.execute(
            "SELECT * FROM analysis_runs WHERE repository_id = ? ORDER BY started_at DESC, id DESC",
            (repository_id,),
        ).fetchall()
        return [self._decode_run(dict(r)) for r in rows]

    @staticmethod
    def _decode_run(run: dict[str, Any]) -> dict[str, Any]:
        for key, default in (("stages", []), ("tool_statuses", []), ("warnings", []), ("improvements", []),
                             ("skipped", []), ("config", {}), ("languages", {}), ("health", None)):
            run[key] = _json(run.get(key), default)
        run["degraded"] = bool(run.get("degraded"))
        return run

    def load(self, run_id: str) -> RunBundle:
        row = self._conn.execute("SELECT * FROM analysis_runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise StoreError(f"Analysis {run_id} no longer exists in the database.")
        run = self._decode_run(dict(row))
        repo = self._conn.execute("SELECT * FROM repositories WHERE id = ?", (run["repository_id"],)).fetchone()
        if repo is None:
            raise StoreError("The repository of this analysis no longer exists.")

        def frame(table: str, order: str) -> pd.DataFrame:
            return pd.read_sql_query(f"SELECT * FROM {table} WHERE run_id = ? ORDER BY {order}",  # noqa: S608
                                     self._conn, params=(run_id,))

        files = frame("file_metrics", "path")
        functions = frame("function_metrics", "path, line")
        classes = frame("class_metrics", "path, line")
        findings = frame("findings", "seq")
        findings["data"] = findings["data"].map(lambda v: _json(v, {}))
        graph = None
        if self._has_graph:
            g = self._conn.execute("SELECT * FROM import_graphs WHERE run_id = ?", (run_id,)).fetchone()
            if g is not None:
                graph = {
                    "edges": _json(g["edges"], []), "nodes": _json(g["nodes"], []),
                    "external_modules": _json(g["external_modules"], {}),
                    "stdlib_modules": _json(g["stdlib_modules"], []),
                    "unresolved_relative": g["unresolved_relative"], "python_files": g["python_files"],
                }
        health = run.get("health") or {}
        return RunBundle(
            repository=dict(repo), run=run, files=files, functions=functions, classes=classes,
            findings=findings, graph=graph, categories=list(health.get("categories", [])),
        )
