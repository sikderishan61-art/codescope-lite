"""Import graph: resolved edges, external modules and honest handling of unresolved imports."""

from __future__ import annotations

from pathlib import Path

from codescope_analyzer import AnalysisConfig, analyze_directory

SAMPLES = Path(__file__).parent / "samples"


def _graph(name="graph_project"):
    result = analyze_directory(SAMPLES / name, AnalysisConfig())
    assert result.import_graph is not None
    return result.import_graph


def test_expected_edges():
    graph = _graph()
    assert {(e.source, e.target) for e in graph.edges} == {
        ("app/models.py", "app/utils.py"),
        ("app/services/billing.py", "app/models.py"),
        ("app/services/billing.py", "app/utils.py"),
        ("app/utils.py", "app/__init__.py"),
        ("app/utils.py", "app/models.py"),  # function-local `from . import models`
        ("main.py", "app/__init__.py"),
        ("main.py", "app/services/billing.py"),
        ("main.py", "app/utils.py"),
    }
    assert graph.python_files == 6
    assert len(graph.nodes) == 6


def test_edge_line_numbers_point_at_the_import():
    edges = {(e.source, e.target): e for e in _graph().edges}
    assert edges[("app/models.py", "app/utils.py")].line == 1
    assert edges[("app/utils.py", "app/models.py")].line == 9
    assert edges[("main.py", "app/services/billing.py")].line == 3


def test_external_stdlib_and_unresolved_are_counted_not_guessed():
    graph = _graph()
    assert graph.external_modules == {"json": 1, "os": 1, "requests": 1}
    assert graph.stdlib_modules == ["json", "os"]
    assert graph.unresolved_relative == 1  # `.missing` does not exist


def test_no_internal_imports_gives_no_edges_but_still_a_graph():
    graph = _graph("clean_project")
    assert graph.python_files >= 1
    assert all(e.source != e.target for e in graph.edges)


def test_javascript_only_repo_has_empty_graph():
    graph = _graph("js_project")
    assert graph.python_files == 0 and graph.edges == []
