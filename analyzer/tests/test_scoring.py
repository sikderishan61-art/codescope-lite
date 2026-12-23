from __future__ import annotations

import pytest

from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.models import (
    Category,
    FileMetric,
    Finding,
    FunctionMetric,
    Severity,
    ToolStatus,
)
from codescope_analyzer.scoring import band_points, compute_health, grade_for, mi_points

CFG = AnalysisConfig()


def _fn(loc: int, cc: int, cog: int = 0) -> FunctionMetric:
    return FunctionMetric("a.py", "f", "f", "function", 1, loc, loc, 0, cc, "A", cog, 0)


def _file(sloc: int = 100, mi: float = 80.0, unused: int = 0) -> FileMetric:
    return FileMetric("a.py", "python", 1, loc=sloc, sloc=sloc, maintainability_index=mi, unused_imports=unused, code_lines=sloc)


OK = [ToolStatus("ruff", "ok"), ToolStatus("eslint", "not_applicable")]


def _cat(health, cid):
    return next(c for c in health.categories if c.id == cid)


def test_band_points_and_mi_points_are_continuous_and_documented() -> None:
    assert [band_points(v, 10) for v in (10, 11, 20, 21, 30, 31)] == [100, 60, 60, 30, 30, 0]
    assert mi_points(80) == 100 and mi_points(50) == 100
    assert mi_points(20) == pytest.approx(70) and mi_points(10) == pytest.approx(40) and mi_points(0) == 0
    assert mi_points(35) == pytest.approx(85)


def test_grade_boundaries() -> None:
    assert [grade_for(s) for s in (100, 90, 89.9, 80, 70, 60, 59.9)] == ["A", "A", "B", "B", "C", "D", "F"]


def test_complexity_score_is_loc_weighted_min_of_bands() -> None:
    # 80 lines at 100 points, 20 lines (cc 15 -> 60 points) => (80*100 + 20*60)/100 = 92
    h = compute_health([_file()], [_fn(80, 3), _fn(20, 15)], [], OK, CFG, 0, 100)
    assert _cat(h, "complexity").score == 92.0
    # cognitive band can lower a function whose cyclomatic is fine
    h = compute_health([_file()], [_fn(100, 3, cog=40)], [], OK, CFG, 0, 100)
    assert _cat(h, "complexity").score == 30.0


def test_duplication_unused_imports_and_quality_formulas() -> None:
    quality = [Finding("ruff:B006", Severity.SERIOUS, Category.QUALITY, "ruff", "a.py", 1, "t", "m")] * 2
    h = compute_health([_file(sloc=1000, unused=5)], [_fn(10, 1)], quality, OK, CFG, 100, 1000)
    assert _cat(h, "duplication").score == 50.0  # 10% duplicated -> 100 - 5*10
    assert _cat(h, "unused-imports").score == 50.0  # 5 per KLOC -> 100 - 10*5
    assert _cat(h, "code-quality").score == 80.0  # 2 serious = 10 pts / 1 KLOC -> 100 - 2*10


def test_overall_score_is_weighted_mean() -> None:
    h = compute_health([_file(sloc=1000, mi=80, unused=5)], [_fn(10, 1)], [], OK, CFG, 100, 1000)
    expected = 0.30 * 100 + 0.20 * 100 + 0.20 * 50 + 0.20 * 100 + 0.10 * 50
    assert h.score == pytest.approx(expected)
    assert sum(c.effective_weight for c in h.categories) == pytest.approx(1.0)


def test_unmeasured_categories_are_excluded_and_weights_redistributed() -> None:
    tools = [ToolStatus("ruff", "missing"), ToolStatus("eslint", "not_applicable")]
    h = compute_health([_file()], [_fn(10, 1)], [], tools, CFG, 0, 100)
    quality = _cat(h, "code-quality")
    assert quality.measured is False and quality.score is None and quality.effective_weight == 0
    assert "Not measured" in quality.summary
    assert sum(c.effective_weight for c in h.categories) == pytest.approx(1.0)
    assert h.score == 100.0


def test_nothing_measured_yields_no_score() -> None:
    h = compute_health([], [], [], [ToolStatus("ruff", "disabled")], CFG, 0, 0)
    assert h.score is None and h.grade is None


def test_every_category_documents_its_formula_and_inputs(clean_result) -> None:
    for c in clean_result.health.categories:
        assert c.formula and c.summary and c.inputs
    assert clean_result.health.score == 100.0 and clean_result.health.grade == "A"


def test_sample_score_is_reproducible_from_reported_inputs(messy_result) -> None:
    cats = {c.id: c for c in messy_result.health.categories}
    assert all(c.measured for c in cats.values())
    recomputed = sum(c.effective_weight * c.score for c in cats.values())
    assert messy_result.health.score == pytest.approx(recomputed, abs=0.06)
    assert cats["unused-imports"].inputs["unused_imports"] == 5
