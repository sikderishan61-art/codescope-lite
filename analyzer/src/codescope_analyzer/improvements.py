"""Deterministic improvement suggestions derived from measured findings (no generated text)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from codescope_analyzer.models import (
    SEVERITY_ORDER,
    Category,
    Finding,
    Improvement,
    Severity,
)
from codescope_analyzer.rules import (
    CS_CYCLOMATIC,
    CS_DUP_EXACT,
    CS_DUP_RENAMED,
    CS_UNUSED_IMPORT,
)


def build_improvements(findings: Sequence[Finding], limit: int = 8) -> list[Improvement]:
    items: list[tuple[float, Improvement]] = []

    cx = sorted(
        (f for f in findings if f.rule == CS_CYCLOMATIC),
        key=lambda f: -int(f.data.get("cyclomatic", 0)),
    )
    if cx:
        top = cx[:3]
        items.append((100 + len(cx), Improvement(
            0, f"Refactor the {len(cx)} function(s) above the complexity threshold",
            "Start with the most complex: " + "; ".join(
                f"{f.data.get('function')} (cyclomatic {f.data.get('cyclomatic')})" for f in top),
            CS_CYCLOMATIC, Category.COMPLEXITY, tuple(f"{f.path}:{f.line}" for f in top))))

    serious = [f for f in findings if f.category is Category.QUALITY and SEVERITY_ORDER[f.severity] <= SEVERITY_ORDER[Severity.SERIOUS]]
    if serious:
        by_rule = Counter(f.rule for f in serious).most_common(3)
        items.append((90 + len(serious), Improvement(
            0, f"Fix {len(serious)} critical or serious lint finding(s)",
            "Most frequent: " + ", ".join(f"{r} x{n}" for r, n in by_rule),
            by_rule[0][0], Category.QUALITY,
            tuple(f"{f.path}:{f.line}" for f in serious[:3]))))

    dups = [f for f in findings if f.rule in (CS_DUP_EXACT, CS_DUP_RENAMED)]
    if dups:
        big = max(dups, key=lambda f: int(f.data.get("code_lines", 0)) * len(f.data.get("locations", [])))
        items.append((60 + len(dups), Improvement(
            0, f"Consolidate {len(dups)} duplicated block group(s)",
            f"Largest: {big.data.get('code_lines')} code lines in {len(big.data.get('locations', []))} places "
            "(textual similarity - review before merging).",
            big.rule, Category.DUPLICATION,
            tuple(f"{loc['path']}:{loc['start_line']}" for loc in big.data.get("locations", [])[:3]))))

    unused = [f for f in findings if f.rule == CS_UNUSED_IMPORT and f.severity is not Severity.INFO]
    if unused:
        files = len({f.path for f in unused})
        items.append((40 + len(unused), Improvement(
            0, f"Remove {len(unused)} unused import(s) in {files} file(s)",
            "Safe to delete unless they are intentional re-exports.",
            CS_UNUSED_IMPORT, Category.IMPORTS, tuple(f"{f.path}:{f.line}" for f in unused[:3]))))

    warnings = [f for f in findings if f.category is Category.QUALITY and f.severity is Severity.WARNING]
    if warnings:
        by_rule = Counter(f.rule for f in warnings).most_common(3)
        items.append((20 + len(warnings), Improvement(
            0, f"Review {len(warnings)} lint warning(s)",
            "Most frequent: " + ", ".join(f"{r} x{n}" for r, n in by_rule),
            by_rule[0][0], Category.QUALITY, tuple(f"{f.path}:{f.line}" for f in warnings[:3]))))

    items.sort(key=lambda pair: -pair[0])
    return [
        Improvement(i + 1, imp.title, imp.detail, imp.rule, imp.category, imp.locations)
        for i, (_, imp) in enumerate(items[:limit])
    ]
