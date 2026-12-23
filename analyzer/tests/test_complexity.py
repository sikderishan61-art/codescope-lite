from __future__ import annotations

import ast
from pathlib import Path

from codescope_analyzer.analyzers.cognitive import cognitive_complexity
from codescope_analyzer.analyzers.complexity import analyze_python_file
from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.models import FileMetric, Severity

SAMPLES = Path(__file__).parent / "samples"


def _fn(src: str):
    return ast.parse(src).body[0]


def test_cognitive_complexity_hand_computed_example() -> None:
    node = _fn(
        "def f(a, b):\n"
        "    if a:\n"                    # +1
        "        for x in b:\n"          # +2 (nesting 1)
        "            if x:\n"            # +3 (nesting 2)
        "                pass\n"
        "            elif x > 1:\n"      # +1
        "                pass\n"
        "            else:\n"            # +1
        "                pass\n"
        "    return a and b\n"           # +1
    )
    assert cognitive_complexity(node) == (9, 3)


def test_cognitive_boolean_sequences_and_ternary_and_recursion() -> None:
    assert cognitive_complexity(_fn("def h(a, b, c):\n    return a and b or c\n"))[0] == 2
    assert cognitive_complexity(_fn("def h(a, b, c):\n    return a and b and c\n"))[0] == 1
    assert cognitive_complexity(_fn("def g(n):\n    return g(n - 1) if n else 0\n"))[0] == 2


def test_nested_functions_are_scored_separately() -> None:
    node = _fn("def outer(x):\n    def inner(y):\n        if y:\n            return 1\n    return inner\n")
    assert cognitive_complexity(node)[0] == 0


def test_sample_functions_match_hand_computed_values(messy_result) -> None:
    by_name = {f.qualname: f for f in messy_result.functions if f.path == "complexity_cases.py"}
    assert by_name["simple"].cyclomatic == 1
    assert by_name["branchy"].cyclomatic == 12 and by_name["branchy"].cyclomatic_rank == "C"
    assert by_name["branchy"].cognitive == 11
    assert by_name["nested"].cyclomatic == 7
    assert by_name["nested"].cognitive == 21 and by_name["nested"].max_nesting == 6
    assert by_name["Calculator.sign"].cyclomatic == 3 and by_name["Calculator.sign"].kind == "method"
    assert by_name["Calculator.add"].params == 3
    # methods must be listed exactly once (radon reports them twice)
    assert len([f for f in messy_result.functions if f.qualname == "Calculator.add"]) == 1


def test_sample_class_metrics(messy_result) -> None:
    (cls,) = [c for c in messy_result.classes if c.path == "complexity_cases.py"]
    assert (cls.name, cls.methods, cls.cyclomatic, cls.line) == ("Calculator", 2, 3, 47)


def test_complexity_findings_and_severity_ladder(messy_result) -> None:
    cx = {(f.rule, f.line): f for f in messy_result.findings if f.path == "complexity_cases.py"}
    assert set(cx) == {("CS-CX001", 8), ("CS-CX002", 34)}
    assert cx[("CS-CX001", 8)].severity is Severity.WARNING
    assert cx[("CS-CX002", 34)].severity is Severity.WARNING
    assert "12" in cx[("CS-CX001", 8)].message


def test_threshold_is_configurable_and_escalates_severity() -> None:
    src = "def f(x):\n" + "".join(f"    if x == {i}:\n        return {i}\n" for i in range(25)) + "    return -1\n"
    metric = FileMetric("f.py", "python", len(src))
    result = analyze_python_file("f.py", src, metric, AnalysisConfig(complexity_threshold=10))
    (finding,) = [f for f in result.findings if f.rule == "CS-CX001"]
    assert result.functions[0].cyclomatic == 26
    assert finding.severity is Severity.SERIOUS  # > 2T, <= 3T
    relaxed = analyze_python_file("f.py", src, FileMetric("f.py", "python", 1), AnalysisConfig(complexity_threshold=30))
    assert not [f for f in relaxed.findings if f.rule == "CS-CX001"]


def test_unparsable_file_is_reported_not_skipped_silently(messy_result) -> None:
    (finding,) = [f for f in messy_result.findings if f.path == "broken_syntax.py"]
    assert finding.rule == "CS-PARSE001" and finding.line == 1 and finding.severity is Severity.SERIOUS
    metric = next(m for m in messy_result.files if m.path == "broken_syntax.py")
    assert metric.parse_error and metric.maintainability_index is None


def test_maintainability_indicators_are_recorded(clean_result) -> None:
    for metric in clean_result.files:
        assert metric.maintainability_index is not None and metric.maintainability_index > 50
        assert metric.maintainability_rank == "A"


def test_maintainability_index_equals_radons_own_computation():
    """We compute MI from data we already have (faster); it must equal radon's mi_visit exactly."""
    import ast

    from radon.metrics import mi_visit
    from radon.raw import analyze
    from radon.visitors import ComplexityVisitor

    from codescope_analyzer.analyzers.complexity import maintainability_index

    files = [*SAMPLES.rglob("*.py"), *Path(__file__).parents[1].joinpath("src").rglob("*.py")]
    checked = 0
    for path in files:
        text = path.read_text()
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        ours = maintainability_index(tree, analyze(text), ComplexityVisitor.from_ast(tree).total_complexity)
        assert ours == mi_visit(text, multi=True), path
        checked += 1
    assert checked > 25
