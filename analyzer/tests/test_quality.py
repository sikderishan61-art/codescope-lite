from __future__ import annotations

import pytest
from conftest import needs_eslint, needs_ruff

from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.engine import analyze_directory
from codescope_analyzer.models import Severity


def _tool(result, name):
    return next(t for t in result.tool_statuses if t.name == name)


@needs_ruff
def test_ruff_findings_with_location_rule_and_severity(messy_result) -> None:
    found = {(f.rule, f.line): f for f in messy_result.findings if f.path == "lint_cases.py"}
    assert set(found) == {("ruff:B006", 4), ("ruff:S307", 6), ("ruff:E722", 7), ("ruff:S110", 7)}
    assert found[("ruff:B006", 4)].severity is Severity.SERIOUS
    assert found[("ruff:S307", 6)].severity is Severity.SERIOUS
    assert found[("ruff:E722", 7)].severity is Severity.WARNING
    assert all(f.tool == "ruff" and f.column for f in found.values())
    assert _tool(messy_result, "ruff").state == "ok"
    assert _tool(messy_result, "ruff").files_checked == 7


@needs_ruff
def test_ruff_does_not_duplicate_unused_imports_or_syntax_errors(messy_result) -> None:
    assert not [f for f in messy_result.findings if f.rule == "ruff:F401"]
    assert not [f for f in messy_result.findings if f.path == "broken_syntax.py" and f.tool == "ruff"]


@needs_ruff
def test_clean_repository_has_no_findings(clean_result) -> None:
    assert clean_result.findings == []
    assert _tool(clean_result, "ruff").state == "ok"


@needs_ruff
def test_repository_ruff_config_is_ignored(make_repo) -> None:
    root = make_repo({
        "ruff.toml": 'select = ["ALL"]\n',
        "pyproject.toml": '[tool.ruff]\nselect = ["ALL"]\nline-length = 1\n',
        "a.py": "def f():\n    return 1\n",
    })
    result = analyze_directory(root, AnalysisConfig(run_eslint=False))
    assert result.findings == []


def test_missing_ruff_is_reported_and_not_scored(make_repo, monkeypatch) -> None:
    monkeypatch.setenv("CODESCOPE_RUFF", "/nonexistent/ruff")
    root = make_repo({"a.py": "def f():\n    return 1\n"})
    result = analyze_directory(root, AnalysisConfig(run_eslint=False))
    status = _tool(result, "ruff")
    assert status.state == "missing" and "NOT performed" in (status.detail or "")
    assert status.files_not_checked == 1
    quality = next(c for c in result.health.categories if c.id == "code-quality")
    assert quality.measured is False and "ruff missing" in quality.summary
    assert result.degraded is True
    assert any("ruff" in w and "missing" in w for w in result.warnings)
    assert [s for s in result.stages if s.id == "quality"][0].status == "failed"


def test_missing_eslint_is_reported(make_repo, monkeypatch) -> None:
    monkeypatch.setenv("CODESCOPE_ESLINT", "/nonexistent/eslint")
    root = make_repo({"a.js": "var x = 1;\n"})
    result = analyze_directory(root, AnalysisConfig(run_ruff=False))
    assert _tool(result, "eslint").state == "missing"
    assert next(c for c in result.health.categories if c.id == "code-quality").measured is False


def test_disabled_tools_are_reported_as_disabled(make_repo) -> None:
    result = analyze_directory(make_repo({"a.py": "x = 1\n"}), AnalysisConfig(run_ruff=False, run_eslint=False))
    assert _tool(result, "ruff").state == "disabled"
    assert next(c for c in result.health.categories if c.id == "code-quality").measured is False


@needs_eslint
def test_eslint_findings_and_typescript_gap_is_visible(js_result) -> None:
    found = {(f.rule, f.line): f for f in js_result.findings if f.path == "app.js"}
    assert set(found) == {("eslint:no-eval", 9), ("eslint:no-unused-vars", 3),
                          ("eslint:no-var", 1), ("eslint:eqeqeq", 8)}
    assert found[("eslint:no-eval", 9)].severity is Severity.SERIOUS
    status = _tool(js_result, "eslint")
    if status.state == "partial":  # no TypeScript parser installed: must be explicit
        assert "TypeScript" in (status.detail or "") and status.files_not_checked == 1
    else:
        assert status.state == "ok"
    assert _tool(js_result, "ruff").state == "not_applicable"


@needs_eslint
def test_eslint_repository_config_is_not_loaded(make_repo, tmp_path) -> None:
    marker = tmp_path / "pwned"
    root = make_repo({
        "eslint.config.js": f"require('fs').writeFileSync({str(marker)!r}, 'x'); module.exports = [];\n",
        "a.js": "var a = 1;\n",
    })
    result = analyze_directory(root, AnalysisConfig(run_ruff=False))
    assert not marker.exists()
    assert any(f.rule == "eslint:no-var" for f in result.findings)


@pytest.mark.parametrize(
    "code,expected",
    [("E902", Severity.CRITICAL), ("F821", Severity.SERIOUS), ("S307", Severity.SERIOUS),
     ("F841", Severity.WARNING), ("B904", Severity.WARNING), ("W291", Severity.INFO),
     ("E225", Severity.INFO), ("invalid-syntax", Severity.SERIOUS)],
)
def test_ruff_severity_classification(code, expected) -> None:
    from codescope_analyzer.rules import ruff_severity

    assert ruff_severity(code) is expected
