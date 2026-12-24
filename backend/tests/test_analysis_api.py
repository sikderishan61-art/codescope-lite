"""End-to-end tests through the HTTP API with a real analyzer run on checked-in sample repos."""

from __future__ import annotations

import io
import shutil
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import (
    AnalysisRunRow,
    ClassMetricRow,
    FileMetricRow,
    FindingRow,
    FunctionMetricRow,
)
from app.services.runs import mark_interrupted_runs

SAMPLES = Path(__file__).resolve().parents[2] / "analyzer" / "tests" / "samples"
API = "/api/v1"


@pytest.fixture
def sample(tmp_path: Path):
    def copy(name: str) -> Path:
        target = tmp_path / name
        shutil.copytree(SAMPLES / name, target)
        return target

    return copy


def register(client: TestClient, path: Path) -> dict:
    response = client.post(f"{API}/repositories", json={"url": str(path), "defaultBranch": "main"})
    assert response.status_code == 201, response.text
    return response.json()


def analyze(client: TestClient, repo_id: str) -> dict:
    response = client.post(f"{API}/repositories/{repo_id}/analyses")
    assert response.status_code == 202, response.text
    runs = client.get(f"{API}/repositories/{repo_id}/analyses").json()
    return runs[0]


@pytest.fixture
def messy(client: TestClient, sample):
    repo = register(client, sample("messy_project"))
    run = analyze(client, repo["id"])
    return repo, run


# ------------------------------------------------------------------------ registration
def test_register_local_directory(client: TestClient, sample) -> None:
    repo = register(client, sample("clean_project"))
    assert repo["name"] == "local/clean_project" and repo["provider"] == "local"
    assert repo["status"] == "never_analyzed" and repo["latestRunId"] is None and repo["healthScore"] is None
    assert client.get(f"{API}/repositories").json()[0]["id"] == repo["id"]


@pytest.mark.parametrize(
    "value,code",
    [("relative/path", 422), ("/definitely/not/here", 422), ("https://github.com/acme/widgets", 422),
     ("git@github.com:acme/widgets.git", 422)],
)
def test_registration_rejects_bad_sources(client: TestClient, value: str, code: int) -> None:
    response = client.post(f"{API}/repositories", json={"url": value})
    assert response.status_code == code
    assert response.json()["detail"]


def test_remote_url_rejection_explains_what_is_supported(client: TestClient) -> None:
    detail = client.post(f"{API}/repositories", json={"url": "https://github.com/a/b"}).json()["detail"]
    assert "cannot be fetched yet" in detail and "upload" in detail


def test_path_outside_allowed_roots_is_rejected(client: TestClient) -> None:
    response = client.post(f"{API}/repositories", json={"url": "/tmp"})  # noqa: S108
    assert response.status_code == 422 and "CODESCOPE_LOCAL_ROOTS" in response.json()["detail"]


def test_duplicate_registration_conflicts(client: TestClient, sample) -> None:
    path = sample("clean_project")
    register(client, path)
    assert client.post(f"{API}/repositories", json={"url": str(path)}).status_code == 409


# ---------------------------------------------------------------------------- the run
def test_analysis_run_is_persisted_with_real_stages_and_tool_statuses(messy, client: TestClient) -> None:
    repo, run = messy
    assert run["status"] == "succeeded" and run["errorMessage"] is None
    assert [s["status"] for s in run["stages"]] == ["done"] * 5 + ["done"]
    assert {t["name"]: t["state"] for t in run["toolStatuses"]}["ruff"] == "ok"
    assert run["filesAnalyzed"] == 7 and run["issuesFound"] == 14 and run["healthScore"] is not None
    assert run["engineVersion"] and run["durationMs"] is not None
    fresh = client.get(f"{API}/repositories").json()[0]
    assert fresh["status"] == "analyzed" and fresh["latestRunId"] == run["id"]
    assert fresh["fileCount"] == 7 and fresh["primaryLanguage"] == "python"


def test_results_are_stored_in_sqlite_tables(messy, db_factory: sessionmaker[Session]) -> None:
    _, run = messy
    with db_factory() as s:
        assert s.scalar(select(func.count()).select_from(FindingRow).where(FindingRow.run_id == run["id"])) == 14
        assert s.scalar(select(func.count()).select_from(FileMetricRow).where(FileMetricRow.run_id == run["id"])) == 7
        assert s.scalar(select(func.count()).select_from(FunctionMetricRow).where(FunctionMetricRow.run_id == run["id"])) == 10
        assert s.scalar(select(func.count()).select_from(ClassMetricRow).where(ClassMetricRow.run_id == run["id"])) == 1
        stored = s.get(AnalysisRunRow, run["id"])
        assert stored is not None and stored.health["categories"] and stored.health_grade


def test_health_report_contains_findings_with_required_fields(messy, client: TestClient) -> None:
    repo, run = messy
    report = client.get(f"{API}/repositories/{repo['id']}/health").json()
    assert report["runId"] == run["id"] and report["issuesTotal"] == 14 and not report["issuesTruncated"]
    for issue in report["issues"]:
        assert issue["path"] and issue["rule"] and issue["message"] and issue["severity"] and issue["tool"]
    by_key = {(i["rule"], i["path"], i["line"]): i for i in report["issues"]}
    cx = by_key[("CS-CX001", "complexity_cases.py", 8)]
    assert cx["severity"] == "warning" and cx["suggestion"] and cx["categoryId"] == "complexity"
    assert by_key[("ruff:S307", "lint_cases.py", 6)]["severity"] == "serious"
    assert by_key[("CS-IMP001", "import_cases.py", 4)]["data"]["bound_name"] == "j"
    dup = by_key[("CS-DUP001", "dup_a.py", 4)]
    assert dup["data"]["semantic_equivalence"] == "not_assessed" and len(dup["data"]["locations"]) == 2


def test_health_score_is_transparent_and_reproducible(messy, client: TestClient) -> None:
    repo, _ = messy
    report = client.get(f"{API}/repositories/{repo['id']}/health").json()
    assert report["method"] and report["grade"] in "ABCDF"
    assert all(c["formula"] and c["inputs"] is not None for c in report["categories"])
    recomputed = sum(c["effectiveWeight"] * c["score"] for c in report["categories"] if c["measured"])
    assert report["score"] == pytest.approx(recomputed, abs=0.06)
    assert report["improvements"] and report["improvements"][0]["priority"] == 1


def test_overview_matches_stored_data_and_never_invents_unmeasured_values(messy, client: TestClient) -> None:
    repo, run = messy
    overview = client.get(f"{API}/repositories/{repo['id']}/overview").json()
    assert overview["healthScore"] == run["healthScore"]
    assert overview["issuesBySeverity"] == {"critical": 0, "serious": 3, "warning": 9, "info": 2}
    m = overview["metrics"]
    assert m["files"] == 7 and m["openIssues"] == 14 and m["avgCyclomatic"] is not None
    assert m["circularDependencies"] is None and m["architectureViolations"] is None
    assert overview["hotspots"] is None and overview["healthDelta"] is None
    assert any("not collected" in n for n in overview["limitations"])


def test_complexity_report_lists_real_functions(messy, client: TestClient) -> None:
    repo, _ = messy
    report = client.get(f"{API}/repositories/{repo['id']}/complexity").json()
    assert report["threshold"] == 10 and report["summary"]["totalFunctions"] == 10
    assert report["summary"]["maxCyclomatic"] == 12 and report["summary"]["functionsOverThreshold"] == 1
    assert sum(b["count"] for b in report["distribution"]) == 10
    top = report["files"][0]
    assert top["path"] == "complexity_cases.py" and top["module"] == "complexity_cases"
    assert top["functions"][0] == {**top["functions"][0], "name": "branchy", "cyclomatic": 12, "rank": "C"}
    assert report["classes"][0]["name"] == "Calculator"
    assert all(f["path"] != "broken_syntax.py" for f in report["files"])


def test_findings_endpoint_filters_and_paginates(messy, client: TestClient) -> None:
    repo, _ = messy
    url = f"{API}/repositories/{repo['id']}/findings"
    serious = client.get(url, params={"severity": "serious"}).json()
    assert serious["total"] == 3 and {i["severity"] for i in serious["items"]} == {"serious"}
    assert client.get(url, params={"category": "duplication"}).json()["total"] == 2
    assert client.get(url, params={"path": "lint_cases.py"}).json()["total"] == 4
    assert client.get(url, params={"q": "EVAL"}).json()["total"] >= 1
    page = client.get(url, params={"limit": 5, "offset": 10}).json()
    assert page["total"] == 14 and len(page["items"]) == 4
    assert client.get(url, params={"severity": "bogus"}).status_code == 422


def test_second_run_adds_trend_previous_and_delta(messy, client: TestClient, sample) -> None:
    repo, first = messy
    second = analyze(client, repo["id"])
    assert second["id"] != first["id"]
    overview = client.get(f"{API}/repositories/{repo['id']}/overview").json()
    assert len(overview["healthTrend"]) == 2 and overview["healthDelta"] == 0.0
    assert overview["previous"]["openIssues"] == 14
    assert len(client.get(f"{API}/repositories/{repo['id']}/analyses").json()) == 2
    assert client.get(f"{API}/repositories/{repo['id']}/analyses/{first['id']}").json()["id"] == first["id"]


# ------------------------------------------------------------------- not-yet / failures
def test_results_before_any_analysis_are_conflict_not_empty_success(client: TestClient, sample) -> None:
    repo = register(client, sample("clean_project"))
    for name in ("overview", "health", "complexity", "findings"):
        assert client.get(f"{API}/repositories/{repo['id']}/{name}").status_code == 409
    assert client.get(f"{API}/repositories/nope/overview").status_code == 404


def test_unimplemented_areas_stay_unavailable(client: TestClient, sample) -> None:
    repo = register(client, sample("clean_project"))
    for name in ("dependencies", "architecture", "reports"):
        assert client.get(f"{API}/repositories/{repo['id']}/{name}").status_code == 404


def test_run_with_no_source_files_fails_with_a_reason(client: TestClient, tmp_path: Path) -> None:
    empty = tmp_path / "docs_only"
    empty.mkdir()
    (empty / "README.md").write_text("# nothing to analyse\n")
    repo = register(client, empty)
    run = analyze(client, repo["id"])
    assert run["status"] == "failed" and "No Python" in run["errorMessage"]
    assert client.get(f"{API}/repositories").json()[0]["status"] == "failed"
    assert client.get(f"{API}/repositories/{repo['id']}/overview").status_code == 409


def test_source_removed_after_registration_fails_cleanly(client: TestClient, sample) -> None:
    path = sample("clean_project")
    repo = register(client, path)
    shutil.rmtree(path)
    run = analyze(client, repo["id"])
    assert run["status"] == "failed" and run["errorMessage"]


def test_concurrent_analysis_is_refused(client: TestClient, sample, db_factory) -> None:
    repo = register(client, sample("clean_project"))
    with db_factory() as s:
        s.add(AnalysisRunRow(id="run_busy", repository_id=repo["id"], status="running", stages=[]))
        s.commit()
    assert client.post(f"{API}/repositories/{repo['id']}/analyses").status_code == 409
    assert client.delete(f"{API}/repositories/{repo['id']}").status_code == 409
    assert client.get(f"{API}/repositories").json()[0]["status"] == "analyzing"
    with db_factory() as s:
        assert mark_interrupted_runs(db_factory) == 1
        assert "stopped" in s.get(AnalysisRunRow, "run_busy").error_message


def test_missing_ruff_is_visible_in_run_and_health(client: TestClient, sample, monkeypatch) -> None:
    monkeypatch.setenv("CODESCOPE_RUFF", "/nonexistent/ruff")
    repo = register(client, sample("clean_project"))
    run = analyze(client, repo["id"])
    assert run["status"] == "succeeded" and run["degraded"] is True
    assert {t["name"]: t["state"] for t in run["toolStatuses"]}["ruff"] == "missing"
    assert any("ruff" in w for w in run["warnings"])
    report = client.get(f"{API}/repositories/{repo['id']}/health").json()
    quality = next(c for c in report["categories"] if c["id"] == "code-quality")
    assert quality["measured"] is False and quality["score"] is None and report["degraded"] is True


# ------------------------------------------------------------------ settings and upload
def test_settings_roundtrip_validation_and_effect_on_analysis(client: TestClient, sample) -> None:
    body = client.get(f"{API}/settings").json()
    assert body["analysis"]["complexityThreshold"] == 10
    body["analysis"].update(complexityThreshold=5, excludePatterns=["dup_*"])
    assert client.put(f"{API}/settings", json=body).json()["analysis"]["complexityThreshold"] == 5
    body["analysis"]["complexityThreshold"] = 0
    assert client.put(f"{API}/settings", json=body).status_code == 422
    repo = register(client, sample("messy_project"))
    analyze(client, repo["id"])
    report = client.get(f"{API}/repositories/{repo['id']}/complexity").json()
    assert report["threshold"] == 5 and report["summary"]["functionsOverThreshold"] == 2  # branchy, nested
    health = client.get(f"{API}/repositories/{repo['id']}/health").json()
    assert not [i for i in health["issues"] if i["path"].startswith("dup_")]


def _zip_bytes(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name, text in files.items():
            zf.writestr(name, text)
    return buffer.getvalue()


def test_upload_archive_analyse_and_delete(client: TestClient, settings, db_factory) -> None:
    data = _zip_bytes({"proj-main/app.py": "import os\n\ndef f():\n    return 1\n"})
    response = client.post(f"{API}/repositories/upload", params={"name": "proj-main.zip"}, content=data)
    assert response.status_code == 201, response.text
    repo = response.json()
    assert repo["name"] == "upload/proj-main" and repo["provider"] == "local"
    run = analyze(client, repo["id"])
    assert run["status"] == "succeeded"
    health = client.get(f"{API}/repositories/{repo['id']}/health").json()
    assert [(i["rule"], i["path"], i["line"]) for i in health["issues"]] == [("CS-IMP001", "app.py", 1)]
    workspace = Path(settings.workspace_dir) / repo["id"]
    assert workspace.exists()
    assert client.post(f"{API}/repositories/upload", params={"name": "proj-main.zip"}, content=data).status_code == 409
    assert client.delete(f"{API}/repositories/{repo['id']}").status_code == 204
    assert not workspace.exists()
    with db_factory() as s:
        assert s.scalar(select(func.count()).select_from(FindingRow)) == 0
        assert s.scalar(select(func.count()).select_from(FileMetricRow)) == 0


def test_upload_rejects_zip_slip_garbage_empty_and_oversize(client: TestClient) -> None:
    url = f"{API}/repositories/upload"
    assert client.post(url, params={"name": "x.zip"}, content=_zip_bytes({"../evil.py": "x"})).status_code == 422
    assert client.post(url, params={"name": "x.zip"}, content=b"not an archive").status_code == 422
    assert client.post(url, params={"name": "x.zip"}, content=b"").status_code == 422
    assert client.post(url, params={"name": "x.zip"}, content=b"0" * (1024 * 1024 + 1)).status_code == 413


def test_uploaded_hostile_repo_is_never_executed(client: TestClient, tmp_path: Path) -> None:
    marker = tmp_path / "ran.marker"
    boom = f"from pathlib import Path\nPath({str(marker)!r}).write_text('x')\n"
    data = _zip_bytes({"setup.py": boom, "conftest.py": boom, "pkg/__init__.py": boom,
                       "eslint.config.js": f"require('fs').writeFileSync({str(marker)!r},'x');module.exports=[]"})
    repo = client.post(f"{API}/repositories/upload", params={"name": "evil.zip"}, content=data).json()
    assert analyze(client, repo["id"])["status"] == "succeeded"
    assert not marker.exists()


def test_import_graph_is_saved_with_the_run(client, db_factory, sample):
    from app.db.models import ImportGraphRow

    repo = register(client, sample("graph_project"))
    assert client.post(f"{API}/repositories/{repo['id']}/analyses").status_code in (200, 201, 202)
    with db_factory() as session:
        graph = session.scalar(select(ImportGraphRow))
        assert graph is not None
        assert len(graph.edges) == 8
        assert graph.python_files == 6
        assert graph.external_modules == {"json": 1, "os": 1, "requests": 1}


def test_cli_analyze_saves_a_run_readable_by_the_dashboard(tmp_path):
    import os
    import sqlite3
    import subprocess
    import sys

    db = tmp_path / "cli.db"
    env = {**os.environ, "CODESCOPE_DATABASE_URL": f"sqlite:///{db}", "CODESCOPE_WORKSPACE_DIR": str(tmp_path / "ws"),
           "CODESCOPE_ENVIRONMENT": "development", "CODESCOPE_LOCAL_ROOTS": ""}
    target = SAMPLES / "graph_project"
    proc = subprocess.run([sys.executable, "-m", "app.cli", "analyze", str(target)], env=env, cwd=Path(__file__).resolve().parents[1],
                          capture_output=True, text=True, timeout=120, check=False)
    assert proc.returncode == 0, proc.stderr
    assert "saved run_" in proc.stdout
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM analysis_runs WHERE status='succeeded'").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM import_graphs").fetchone()[0] == 1
    bad = subprocess.run([sys.executable, "-m", "app.cli", "analyze", str(tmp_path / "missing")], env=env,
                         cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, timeout=60, check=False)
    assert bad.returncode == 2 and "not found" in bad.stderr.lower()


def test_shipped_demo_zip_can_be_uploaded_and_gives_the_documented_results(client: TestClient) -> None:
    demo = Path(__file__).resolve().parents[2] / "samples" / "demo-shop.zip"
    response = client.post(f"{API}/repositories/upload", params={"name": "demo-shop.zip"}, content=demo.read_bytes())
    assert response.status_code == 201, response.text
    repo = response.json()
    assert analyze(client, repo["id"])["status"] in ("succeeded",)
    issues = client.get(f"{API}/repositories/{repo['id']}/health").json()["issues"]
    found = {(i["rule"], i["path"], i["line"]) for i in issues}
    assert ("CS-CX001", "shop/pricing.py", 6) in found
    assert {("CS-IMP001", "shop/pricing.py", n) for n in (1, 2, 3)} <= found
    assert ("CS-DUP001", "shop/invoices.py", 1) in found
    complexity = client.get(f"{API}/repositories/{repo['id']}/complexity").json()
    top = max((fn for f in complexity["files"] for fn in f["functions"]), key=lambda fn: fn["cyclomatic"])
    assert (top["name"], top["cyclomatic"]) == ("shipping_cost", 11)
