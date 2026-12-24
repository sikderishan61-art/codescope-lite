"""Analyzer limitations shown in the dashboard and in every exported report.

The general list is fixed text about how the engine works. `run_limitations` adds what is true of
one specific run (missing tools, skipped files, unmeasured score categories).
"""

from __future__ import annotations

from typing import Any

GENERAL = (
    "Static analysis only: no code is run, so runtime behaviour, tests and dynamic imports "
    "(`getattr`, `importlib`, `eval`) are not seen.",
    "Complexity, maintainability index, unused-import detection and the import graph cover Python only. "
    "JavaScript and TypeScript files get duplicate detection and ESLint results.",
    "Duplicate findings are textual similarity (identical tokens, optionally ignoring names and literals). "
    "They do not prove the code is semantically equivalent or meant to change together.",
    "The JavaScript/TypeScript tokenizer used for duplicate detection is approximate.",
    "The import graph contains only imports that resolve to a file inside the repository. Namespace packages "
    "(folders without `__init__.py`) and ambiguous module names are not resolved.",
    "Cognitive complexity follows the SonarSource definition approximately and may differ from SonarQube.",
    "The Code Health score is a heuristic summary of the documented formulas, not a verdict on quality. "
    "Categories that could not be measured are excluded and their weight is redistributed. "
    "Code quality and unused imports are scored per thousand lines, so very small repositories "
    "(such as the 66-line sample) score much lower than their size suggests.",
    "Git history is not analysed, so churn and hotspot metrics are not available.",
)


def run_limitations(run: dict[str, Any], categories: list[dict[str, Any]], graph: dict[str, Any] | None) -> list[str]:
    items: list[str] = []
    for tool in run.get("tool_statuses", []):
        if tool["state"] in ("missing", "failed", "partial", "disabled"):
            detail = f" - {tool['detail']}" if tool.get("detail") else ""
            items.append(f"{tool['name']}: {tool['state']}{detail}")
    for cat in categories:
        if not cat.get("measured"):
            items.append(f"Score category not measured: {cat['label']} (excluded from the score).")
    skipped = run.get("skipped") or []
    if skipped:
        items.append(f"{len(skipped)} file(s) were skipped (binary, too large, unreadable, symlink or over the file cap).")
    for warning in run.get("warnings", []):
        items.append(str(warning))
    if graph is None:
        items.append("Import graph: not collected for this analysis (saved by an analyzer older than 0.4.0). "
                     "Run a new analysis to collect it.")
    return items
