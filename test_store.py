from __future__ import annotations

import sqlite3

import pytest

from codescope_dashboard.store import DEFAULT_DB, Store, StoreError, resolve_db_path


def test_lists_repositories_with_run_counts(store):
    repos = {r["name"]: r for r in store.repositories()}
    assert set(repos) == {"local/messy_project", "local/graph_project", "local/js_project", "local/hostile"}
    assert repos["local/messy_project"]["run_count"] == 2
    assert repos["local/graph_project"]["succeeded_count"] == 1


def test_runs_are_newest_first_with_decoded_json(store, lab):
    repo = next(r for r in store.repositories() if r["name"] == "local/messy_project")
    runs = store.runs(repo["id"])
    assert [r["id"] for r in runs] == [lab.messy_run2, lab.messy_run1]
    assert isinstance(runs[0]["tool_statuses"], list) and isinstance(runs[0]["config"], dict)
    assert runs[0]["engine_version"] == "0.4.0"


def test_loaded_bundle_matches_known_analysis(messy1):
    assert len(messy1.files) == 7 and len(messy1.findings) == 14
    assert messy1.findings["severity"].value_counts().to_dict() == {"warning": 9, "serious": 3, "info": 2}
    assert int((messy1.findings["rule"] == "CS-IMP001").sum()) == 5
    assert messy1.run["files_analyzed"] == 7
    branchy = messy1.functions[messy1.functions["qualname"] == "branchy"].iloc[0]
    assert (branchy.cyclomatic, branchy.cognitive) == (12, 11)
    assert [c["id"] for c in messy1.categories]  # category scores saved with the run


def test_findings_data_is_decoded(messy1):
    dup = messy1.findings[messy1.findings["rule"] == "CS-DUP001"].iloc[0]
    assert dup["data"]["semantic_equivalence"] == "not_assessed"
    assert len(dup["data"]["locations"]) == 2


def test_graph_loaded_only_when_collected(graph_bundle, lab, tmp_path):
    assert graph_bundle.graph is not None and len(graph_bundle.graph["edges"]) == 8
    # a run saved before the graph table existed has no row: that must read as "not collected", not "empty"
    copy = tmp_path / "old.db"
    copy.write_bytes(lab.db_path.read_bytes())
    for suffix in ("-wal", "-shm"):
        src = lab.db_path.with_name(lab.db_path.name + suffix)
        if src.exists():
            copy.with_name(copy.name + suffix).write_bytes(src.read_bytes())
    with sqlite3.connect(copy) as conn:
        conn.execute("DELETE FROM import_graphs WHERE run_id = ?", (lab.graph_run,))
    old = Store(copy)
    try:
        assert old.load(lab.graph_run).graph is None
    finally:
        old.close()


def test_connection_is_read_only(lab):
    store = lab.store()
    try:
        with pytest.raises(sqlite3.OperationalError):
            store._conn.execute("DELETE FROM findings")
    finally:
        store.close()


def test_missing_and_foreign_databases_give_clear_errors(tmp_path):
    with pytest.raises(StoreError, match="No database"):
        Store(tmp_path / "nope.db")
    other = tmp_path / "other.db"
    with sqlite3.connect(other) as conn:
        conn.execute("CREATE TABLE t (x)")
    with pytest.raises(StoreError, match="not a CodeScope database"):
        Store(other)


def test_unknown_run_is_an_error(store):
    with pytest.raises(StoreError):
        store.load("run_missing")


def test_resolve_db_path(monkeypatch):
    monkeypatch.delenv("CODESCOPE_DATABASE_URL", raising=False)
    assert resolve_db_path() == DEFAULT_DB
    assert str(resolve_db_path("sqlite:////tmp/x.db")) == "/tmp/x.db"
    assert str(resolve_db_path("sqlite:///./data/x.db")) == "data/x.db"
    with pytest.raises(StoreError):
        resolve_db_path("postgresql://x")
    with pytest.raises(StoreError):
        resolve_db_path("sqlite://")
