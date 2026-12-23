"""Transparent Code Health score.

The score is a weighted mean of up to five category scores (each 0-100, higher is healthier).
Every category has a documented formula computed only from measured values; a category whose
inputs were not measured (tool missing, language unsupported) is reported as *not measured* and
its weight is redistributed over the measured categories. The result always says which categories
it covers. Full description: docs/analysis-engine.md.
"""

from __future__ import annotations

from collections.abc import Sequence

from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.models import (
    CategoryScore,
    FileMetric,
    Finding,
    FunctionMetric,
    HealthScore,
    Severity,
    ToolStatus,
)

WEIGHTS: dict[str, float] = {
    "complexity": 0.30,
    "maintainability": 0.20,
    "duplication": 0.20,
    "code-quality": 0.20,
    "unused-imports": 0.10,
}
LABELS = {
    "complexity": "Complexity",
    "maintainability": "Maintainability",
    "duplication": "Duplication",
    "code-quality": "Code quality",
    "unused-imports": "Unused imports",
}
SEVERITY_WEIGHT = {
    Severity.CRITICAL: 10.0,
    Severity.SERIOUS: 5.0,
    Severity.WARNING: 2.0,
    Severity.INFO: 0.5,
}
METHOD = (
    "Weighted mean of measured category scores; weights of unmeasured categories are redistributed. "
    "Grades: A >= 90, B >= 80, C >= 70, D >= 60, otherwise F."
)


def grade_for(score: float) -> str:
    for threshold, letter in ((90, "A"), (80, "B"), (70, "C"), (60, "D")):
        if score >= threshold:
            return letter
    return "F"


def band_points(value: int, threshold: int) -> int:
    """Banded points for a complexity value relative to its threshold T."""
    if value <= threshold:
        return 100
    if value <= 2 * threshold:
        return 60
    if value <= 3 * threshold:
        return 30
    return 0


def mi_points(mi: float) -> float:
    """Piecewise-linear mapping of Radon's maintainability index to 0-100 points.

    Radon grades 20+ as rank A, so a healthy file usually sits between 40 and 80. The mapping is
    continuous: MI >= 50 -> 100; 20 -> 70; 10 -> 40; 0 -> 0.
    """
    if mi >= 50:
        return 100.0
    if mi >= 20:
        return 70 + 30 * (mi - 20) / 30
    if mi >= 10:
        return 40 + 30 * (mi - 10) / 10
    return max(0.0, 40 * mi / 10)


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, value))


def _not_measured(cid: str, formula: str, reason: str) -> CategoryScore:
    return CategoryScore(cid, LABELS[cid], WEIGHTS[cid], False, None, 0.0, formula, {}, f"Not measured: {reason}")


def compute_health(
    files: Sequence[FileMetric],
    functions: Sequence[FunctionMetric],
    findings: Sequence[Finding],
    tool_statuses: Sequence[ToolStatus],
    config: AnalysisConfig,
    duplicated_units: int,
    code_units: int,
) -> HealthScore:
    parsed_py = [f for f in files if f.language == "python" and f.parse_error is None]
    categories: list[CategoryScore] = []

    # 1. Complexity ------------------------------------------------------------------
    formula = (
        "Each function earns points = min(cyclomatic band, cognitive band) where a band is 100 if "
        "value <= T, 60 if <= 2T, 30 if <= 3T, else 0 (T = threshold). Score = mean of points "
        "weighted by function length in lines."
    )
    if functions:
        total_loc = sum(f.loc for f in functions)
        points = sum(
            f.loc * min(
                band_points(f.cyclomatic, config.complexity_threshold),
                band_points(f.cognitive, config.cognitive_threshold),
            )
            for f in functions
        )
        score = _clamp(points / total_loc)
        over = sum(1 for f in functions if f.cyclomatic > config.complexity_threshold)
        categories.append(CategoryScore(
            "complexity", LABELS["complexity"], WEIGHTS["complexity"], True, round(score, 1), 0.0, formula,
            {"functions": len(functions), "functions_over_cyclomatic_threshold": over,
             "cyclomatic_threshold": config.complexity_threshold,
             "cognitive_threshold": config.cognitive_threshold},
            f"{over} of {len(functions)} functions exceed cyclomatic complexity {config.complexity_threshold}.",
        ))
    else:
        categories.append(_not_measured("complexity", formula, "no Python functions were analysed (complexity covers Python only)."))

    # 2. Maintainability ---------------------------------------------------------------
    formula = (
        "Mean of file points weighted by source lines, over parsed Python files. File points come "
        "from Radon's maintainability index MI: 100 if MI >= 50; 70 + 30*(MI-20)/30 for 20-50; "
        "40 + 30*(MI-10)/10 for 10-20; 40*MI/10 below 10."
    )
    mi_files = [f for f in parsed_py if f.maintainability_index is not None and f.sloc > 0]
    if mi_files:
        weight = sum(f.sloc for f in mi_files)
        score = _clamp(sum(f.sloc * mi_points(f.maintainability_index or 0) for f in mi_files) / weight)
        mean_mi = sum(f.sloc * (f.maintainability_index or 0) for f in mi_files) / weight
        low = sum(1 for f in mi_files if (f.maintainability_index or 0) < 20)
        categories.append(CategoryScore(
            "maintainability", LABELS["maintainability"], WEIGHTS["maintainability"], True, round(score, 1), 0.0,
            formula, {"files": len(mi_files), "weighted_mean_mi": round(mean_mi, 1), "files_below_mi_20": low},
            f"Weighted mean maintainability index {mean_mi:.1f}; {low} file(s) below 20.",
        ))
    else:
        categories.append(_not_measured("maintainability", formula, "no parsed Python source lines (maintainability covers Python only)."))

    # 3. Duplication -------------------------------------------------------------------
    formula = "100 - 5 * duplicated_percent (0% -> 100, 20% or more -> 0). duplicated_percent = duplicated code lines / code lines."
    if code_units > 0:
        pct = 100.0 * duplicated_units / code_units
        categories.append(CategoryScore(
            "duplication", LABELS["duplication"], WEIGHTS["duplication"], True, round(_clamp(100 - 5 * pct), 1), 0.0,
            formula, {"duplicated_lines": duplicated_units, "code_lines": code_units, "duplicated_percent": round(pct, 2),
                      "min_lines": config.duplicate_min_lines},
            f"{pct:.1f}% of code lines sit in duplicated blocks (textual similarity).",
        ))
    else:
        categories.append(_not_measured("duplication", formula, "no tokenisable source lines."))

    # 4. Code quality ------------------------------------------------------------------
    formula = (
        "100 - 2 * weighted_findings_per_kloc, floored at 0. Weights: critical 10, serious 5, "
        "warning 2, info 0.5. Counts Ruff/ESLint findings and parse errors; KLOC = thousand source "
        "lines in the languages that were actually linted."
    )
    ran = [t for t in tool_statuses if t.name in ("ruff", "eslint") and t.state in ("ok", "partial")]
    applicable_missing = [t for t in tool_statuses if t.name in ("ruff", "eslint") and t.state in ("missing", "failed")]
    if ran:
        linted_langs: set[str] = set()
        if any(t.name == "ruff" for t in ran):
            linted_langs.add("python")
        if any(t.name == "eslint" for t in ran):
            linted_langs |= {"javascript", "typescript"}
        sloc = sum(f.sloc for f in files if f.language in linted_langs)
        quality = [f for f in findings if f.category.value == "code-quality"]
        weighted = sum(SEVERITY_WEIGHT[f.severity] for f in quality)
        kloc = max(sloc / 1000.0, 0.1)
        density = weighted / kloc
        summary = f"{len(quality)} finding(s); weighted density {density:.1f} per KLOC."
        if applicable_missing:
            summary += " Excludes " + ", ".join(t.name for t in applicable_missing) + " (did not run)."
        categories.append(CategoryScore(
            "code-quality", LABELS["code-quality"], WEIGHTS["code-quality"], True, round(_clamp(100 - 2 * density), 1), 0.0,
            formula, {"findings": len(quality), "weighted_points": round(weighted, 1), "kloc": round(kloc, 2),
                      "tools": [t.name for t in ran]},
            summary,
        ))
    else:
        reason = "no linting tool ran" if applicable_missing else "no lintable files"
        if applicable_missing:
            reason += ": " + ", ".join(f"{t.name} {t.state}" for t in applicable_missing)
        categories.append(_not_measured("code-quality", formula, reason + "."))

    # 5. Unused imports ----------------------------------------------------------------
    formula = "100 - 10 * unused_imports_per_kloc, floored at 0 (10 or more per 1,000 source lines -> 0). Probable re-exports in __init__.py and wildcard imports are not counted."
    if parsed_py:
        sloc = sum(f.sloc for f in parsed_py)
        unused = sum(f.unused_imports or 0 for f in parsed_py)
        kloc = max(sloc / 1000.0, 0.1)
        per_kloc = unused / kloc
        categories.append(CategoryScore(
            "unused-imports", LABELS["unused-imports"], WEIGHTS["unused-imports"], True,
            round(_clamp(100 - 10 * per_kloc), 1), 0.0, formula,
            {"unused_imports": unused, "python_kloc": round(kloc, 2), "per_kloc": round(per_kloc, 2)},
            f"{unused} unused import(s) in {sloc} Python source lines.",
        ))
    else:
        categories.append(_not_measured("unused-imports", formula, "no parsed Python files (import analysis covers Python only)."))

    measured_weight = sum(c.weight for c in categories if c.measured)
    final: list[CategoryScore] = []
    total = 0.0
    for c in categories:
        if c.measured and c.score is not None and measured_weight > 0:
            eff = c.weight / measured_weight
            total += eff * c.score
            final.append(CategoryScore(c.id, c.label, c.weight, True, c.score, round(eff, 4), c.formula, c.inputs, c.summary))
        else:
            final.append(c)
    if measured_weight == 0:
        return HealthScore(None, None, tuple(final), METHOD)
    score = round(total, 1)
    return HealthScore(score, grade_for(score), tuple(final), METHOD)
