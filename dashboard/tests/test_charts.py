"""Each chart's plotted values must equal what is saved; unmeasured data gives None, never a blank chart."""

from __future__ import annotations

import plotly.io as pio

from codescope_dashboard import charts


def test_severity_chart_counts_equal_saved_findings(messy1):
    fig = charts.severity_breakdown(messy1.findings)
    assert dict(zip(fig.data[0].y, fig.data[0].x, strict=True)) == {"serious": 3, "warning": 9, "info": 2}
    assert charts.severity_breakdown(messy1.findings.iloc[0:0]) is None


def test_language_chart_uses_saved_source_lines(messy1, js_bundle):
    fig = charts.language_distribution(messy1.run["languages"], messy1.files)
    assert dict(zip(fig.data[0].y, fig.data[0].x, strict=True)) == messy1.run["languages"]
    assert charts.language_distribution({}, messy1.files) is None
    assert set(charts.language_distribution(js_bundle.run["languages"], js_bundle.files).data[0].y) <= {"javascript", "typescript"}


def test_complexity_distribution_accounts_for_every_function(messy1):
    fig = charts.complexity_distribution(messy1.functions)
    assert sum(fig.data[0].y) == len(messy1.functions) == 10
    buckets = dict(zip(fig.data[0].x, fig.data[0].y, strict=True))
    assert buckets["C (11-20)"] == 1  # only `branchy` (CC 12) is above 10
    assert charts.complexity_distribution(messy1.functions.iloc[0:0]) is None
    assert sum(charts.cognitive_distribution(messy1.functions).data[0].x) == int(messy1.functions["cognitive"].sum())


def test_top_functions_ranks_by_chosen_metric(messy1):
    by_cc = charts.top_functions(messy1.functions, "cyclomatic", 3)
    assert by_cc.data[0].y[0].startswith("branchy")
    assert list(by_cc.data[0].x) == sorted(by_cc.data[0].x, reverse=True)
    by_cog = charts.top_functions(messy1.functions, "cognitive", 3)
    assert by_cog.data[0].y[0].startswith("nested")  # cognitive 21
    assert by_cog.data[0].x[0] == 21


def test_unmeasured_complexity_gives_no_chart(js_bundle):
    assert js_bundle.functions.empty
    assert charts.complexity_distribution(js_bundle.functions) is None
    assert charts.top_functions(js_bundle.functions) is None
    assert charts.maintainability_scatter(js_bundle.files) is None


def test_maintainability_scatter_only_plots_measured_files(messy1):
    fig = charts.maintainability_scatter(messy1.files)
    measured = messy1.files["maintainability_index"].notna().sum()
    assert len(fig.data[0].x) == measured and measured >= 1


def test_per_file_unused_imports_chart(messy1):
    fig = charts.per_file_counts(messy1.files, "unused_imports", "t")
    assert sum(fig.data[0].x) == 5
    assert fig.data[0].y[0] == "import_cases.py"
    assert charts.per_file_counts(messy1.files, "no_such_column", "t") is None


def test_file_findings_stack_matches_totals(messy1):
    fig = charts.file_findings(messy1.findings, n=50)
    assert sum(sum(t.x) for t in fig.data) == 14


def test_dependency_graph_draws_exactly_the_saved_edges(graph_bundle):
    fig, note = charts.dependency_graph(graph_bundle.graph)
    assert note is None
    assert len(fig.data[0].x) == 8 * 3  # each edge = two points and a gap
    drawn = {n for t in fig.data[1:] for n in t.text}
    assert drawn == {"app/__init__.py", "app/models.py", "app/utils.py", "app/services/billing.py", "main.py"}
    cycle_trace = next(t for t in fig.data if t.name == "in an import cycle")
    assert set(cycle_trace.text) == {"app/models.py", "app/utils.py"}


def test_dependency_graph_with_no_edges_is_none(messy1, js_bundle):
    assert charts.dependency_graph({"edges": [], "nodes": ["a.py"], "python_files": 1})[0] is None


def test_dependency_graph_is_capped_and_says_so():
    edges = [{"source": f"f{i}.py", "target": f"f{i + 1}.py", "line": 1, "count": 1} for i in range(300)]
    fig, note = charts.dependency_graph({"edges": edges, "nodes": [f"f{i}.py" for i in range(301)]})
    assert note and "120" in note and "301" in note
    assert len(fig.data[1].x) <= charts.MAX_GRAPH_NODES


def test_score_history_needs_two_recorded_runs(store, lab):
    repo = next(r for r in store.repositories() if r["name"] == "local/messy_project")
    runs = store.runs(repo["id"])
    fig = charts.score_history(runs)
    assert sorted(fig.data[0].y) == sorted(r["health_score"] for r in runs)
    assert charts.score_history(runs[:1]) is None
    other = next(r for r in store.repositories() if r["name"] == "local/graph_project")
    assert charts.score_history(store.runs(other["id"])) is None


def test_figures_serialise_to_json(messy1, graph_bundle):
    for fig in (charts.severity_breakdown(messy1.findings), charts.dependency_graph(graph_bundle.graph)[0]):
        assert pio.to_json(fig)
