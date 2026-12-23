"""Run the real Streamlit script headlessly (streamlit.testing) against a real analysis database."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture
def at(lab, monkeypatch):
    monkeypatch.setenv("CODESCOPE_DATABASE_URL", f"sqlite:///{lab.db_path}")
    app = AppTest.from_file(APP, default_timeout=90)
    app.run()
    return app


def pick_repo(app: AppTest, name: str) -> AppTest:
    box = app.sidebar.selectbox(key="repo")
    app.sidebar.selectbox(key="repo").select_index(next(i for i, label in enumerate(box.options) if name in label)).run()
    return app


def metrics(app: AppTest) -> dict[str, str]:
    return {m.label: m.value for m in app.metric}


def test_app_renders_without_exceptions(at):
    assert not at.exception
    assert [t.label for t in at.tabs] == ["Overview", "Complexity", "Findings", "Files", "Dependencies",
                                          "History and compare", "Report and export"]
    assert len(at.get("plotly_chart")) >= 3


def test_overview_shows_the_saved_numbers(at, lab):
    pick_repo(at, "messy_project")
    assert not at.exception
    store = lab.store()
    try:
        run = store.runs(next(r for r in store.repositories() if r["name"] == "local/messy_project")["id"])[0]
    finally:
        store.close()
    shown = metrics(at)
    assert shown["Files analysed"] == f"{run['files_analyzed']:,}"
    assert shown["Findings"] == f"{run['issues_found']:,}"
    assert shown["Code Health"] == f"{run['health_score']:,.1f}"


def test_missing_data_is_labelled_for_javascript_repository(at):
    pick_repo(at, "js_project")
    assert not at.exception
    text = " ".join(i.value for i in at.info)
    assert "Complexity was not measured" in text
    assert "Unused imports were not measured" in text


def test_dependencies_tab_for_python_graph(at):
    pick_repo(at, "graph_project")
    assert not at.exception
    shown = metrics(at)
    assert shown["Internal import edges"] == "8"
    assert shown["Import cycles"] == "1"
    assert shown["Unresolved relative imports"] == "1"


def test_history_lists_both_runs_and_compares(at):
    pick_repo(at, "messy_project")
    assert not at.exception
    labels = [m.label for m in at.metric]
    assert "Baseline score" in labels and "Current score" in labels
    assert any("new" in m.value and "resolved" in m.value for m in at.markdown)


def test_history_single_run_explains_why_no_comparison(at):
    pick_repo(at, "graph_project")
    assert not at.exception
    assert any("Comparison needs two successful analyses" in i.value for i in at.info)


def test_findings_filter_by_severity(at):
    pick_repo(at, "messy_project")
    at.multiselect(key="f_sev").set_value(["serious"]).run()
    assert not at.exception
    assert any(c.value == "3 of 14 findings" or c.value.startswith("3 of ") for c in at.caption)


def test_missing_database_shows_actionable_error(tmp_path, monkeypatch):
    monkeypatch.setenv("CODESCOPE_DATABASE_URL", f"sqlite:///{tmp_path / 'absent.db'}")
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert any("No database" in e.value for e in app.error)


def test_esc_neutralises_markdown_images_links_and_emoji_codes():
    from codescope_dashboard.ui import esc

    payload = "a/![x](https://evil.example/p.png) [l](http://e) `c` :material/info: <b>"
    out = esc(payload)
    for ch in "![]()`<>:":
        assert all(out[i - 1] == "\\" for i, c in enumerate(out) if c == ch and i), (ch, out)


def test_untrusted_paths_are_not_rendered_as_markdown(lab, tmp_path, monkeypatch):
    """A directory name can contain `![x](https:` so a file path can read as a Markdown image."""
    (tmp_path / "h").mkdir()
    hostile = type(lab)(tmp_path / "h")
    repo = hostile.root / "repos" / "r"
    nested = repo / "![x](https:" / "evil.example" / "p.png)"
    nested.mkdir(parents=True)
    (nested / "m.py").write_text("def f(:\n")  # unparsable: the path appears in the 'could not be parsed' warning
    (repo / "ok.py").write_text("import os\n")
    hostile.analyze(repo)
    monkeypatch.setenv("CODESCOPE_DATABASE_URL", f"sqlite:///{hostile.db_path}")
    app = AppTest.from_file(APP, default_timeout=60).run()
    assert not app.exception
    rendered = [w.value for w in (*app.warning, *app.markdown, *app.caption)]
    assert not any("![x](https:" in text and "\\!" not in text for text in rendered), rendered
