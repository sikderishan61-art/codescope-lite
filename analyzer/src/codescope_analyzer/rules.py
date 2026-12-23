"""Rule catalogue: stable identifiers, titles and the improvement advice attached to findings.

Rule ids are `CS-<AREA><NNN>` for CodeScope's own analyzers and `<tool>:<code>` for findings
produced by an external tool (for example `ruff:B006` or `eslint:no-eval`).
"""

from __future__ import annotations

from dataclasses import dataclass

from codescope_analyzer.models import Category, Severity


@dataclass(frozen=True, slots=True)
class RuleInfo:
    id: str
    title: str
    category: Category
    suggestion: str


CS_CYCLOMATIC = "CS-CX001"
CS_COGNITIVE = "CS-CX002"
CS_LONG_FUNCTION = "CS-CX003"
CS_LOW_MI = "CS-MI001"
CS_DUP_EXACT = "CS-DUP001"
CS_DUP_RENAMED = "CS-DUP002"
CS_UNUSED_IMPORT = "CS-IMP001"
CS_WILDCARD_IMPORT = "CS-IMP002"
CS_PARSE_ERROR = "CS-PARSE001"

RULES: dict[str, RuleInfo] = {
    r.id: r
    for r in (
        RuleInfo(
            CS_CYCLOMATIC,
            "High cyclomatic complexity",
            Category.COMPLEXITY,
            "Split the function into smaller functions, replace long if/elif chains with a "
            "lookup table or early returns, and move independent branches into helpers.",
        ),
        RuleInfo(
            CS_COGNITIVE,
            "High cognitive complexity",
            Category.COMPLEXITY,
            "Reduce nesting with guard clauses (return/continue early) and extract deeply "
            "nested blocks into named helper functions.",
        ),
        RuleInfo(
            CS_LONG_FUNCTION,
            "Long function",
            Category.COMPLEXITY,
            "Extract cohesive sections into separate functions so each one does a single job.",
        ),
        RuleInfo(
            CS_LOW_MI,
            "Low maintainability index",
            Category.MAINTAINABILITY,
            "Split the module by responsibility and simplify its most complex functions; "
            "the index falls with size, complexity and Halstead volume.",
        ),
        RuleInfo(
            CS_DUP_EXACT,
            "Duplicated code (textually identical)",
            Category.DUPLICATION,
            "Extract the repeated block into one shared function or module and call it from "
            "each location. Review the copies first: identical text does not prove they must "
            "change together.",
        ),
        RuleInfo(
            CS_DUP_RENAMED,
            "Structurally similar code (identical after renaming)",
            Category.DUPLICATION,
            "Check whether the blocks really implement the same behaviour. If they do, "
            "parameterise the differences (names, literals) and share one implementation.",
        ),
        RuleInfo(
            CS_UNUSED_IMPORT,
            "Unused import",
            Category.IMPORTS,
            "Remove the import, or if it is an intentional re-export, list it in `__all__` "
            "or write it as `import x as x`.",
        ),
        RuleInfo(
            CS_WILDCARD_IMPORT,
            "Wildcard import",
            Category.IMPORTS,
            "Import the specific names you need so usage can be verified and name clashes "
            "are visible.",
        ),
        RuleInfo(
            CS_PARSE_ERROR,
            "File could not be parsed",
            Category.QUALITY,
            "Fix the syntax error. Metrics for this file are unavailable until it parses "
            "(Python 2 sources are not supported).",
        ),
    )
}

# --- Ruff severity classification -------------------------------------------------------
# Documented in docs/analysis-engine.md. Exact codes win over prefixes.
_RUFF_CRITICAL_PREFIXES = ("E9", "F70", "F72")
_RUFF_SERIOUS_CODES = frozenset(
    {
        "F821", "F822", "F823",  # undefined names
        "B006", "B012", "B023",  # mutable default, return in finally, loop-variable capture
        "S102", "S301", "S307", "S324",  # exec, pickle, eval, weak hash
        "S501", "S506",  # TLS verification disabled, unsafe yaml.load
        "S602", "S604", "S605",  # shell=True / shell process
        "S701",  # jinja2 autoescape off
    }
)
_RUFF_INFO_PREFIXES = ("W", "E1", "E2", "E3", "E5")


def ruff_severity(code: str | None) -> Severity:
    if code is None or code == "invalid-syntax":
        return Severity.SERIOUS
    if code.startswith(_RUFF_CRITICAL_PREFIXES):
        return Severity.CRITICAL
    if code in _RUFF_SERIOUS_CODES:
        return Severity.SERIOUS
    if code.startswith(_RUFF_INFO_PREFIXES):
        return Severity.INFO
    return Severity.WARNING


_RUFF_ADVICE: dict[str, str] = {
    "F841": "Remove the unused variable, or use it. Prefix with `_` if the value is intentionally ignored.",
    "F821": "Define or import the name before use; check for typos.",
    "B006": "Use `None` as the default and create the list/dict inside the function.",
    "B008": "Avoid function calls in argument defaults; evaluate them inside the function.",
    "B904": "Use `raise ... from err` (or `from None`) inside `except` blocks.",
    "S101": "Use explicit exceptions for runtime checks; asserts are removed under `python -O`.",
    "S307": "Avoid `eval`; use `ast.literal_eval` for literals or a purpose-built parser.",
    "S102": "Avoid `exec`; restructure so code is not built from strings.",
    "S602": "Pass an argument list and leave `shell=False` so input cannot inject commands.",
    "E722": "Catch specific exception types instead of using a bare `except:`.",
    "E711": "Compare to None with `is` / `is not`.",
    "E712": "Test truthiness directly instead of comparing to True/False.",
}

# --- ESLint classification (rules are fixed by CodeScope's config, see quality_eslint) ---
ESLINT_RULES: dict[str, Severity] = {
    "no-eval": Severity.SERIOUS,
    "no-implied-eval": Severity.SERIOUS,
    "no-new-func": Severity.SERIOUS,
    "no-dupe-keys": Severity.SERIOUS,
    "no-dupe-args": Severity.SERIOUS,
    "no-unsafe-finally": Severity.SERIOUS,
    "no-unsafe-negation": Severity.SERIOUS,
    "use-isnan": Severity.SERIOUS,
    "valid-typeof": Severity.SERIOUS,
    "no-cond-assign": Severity.SERIOUS,
    "no-func-assign": Severity.SERIOUS,
    "no-class-assign": Severity.SERIOUS,
    "no-const-assign": Severity.SERIOUS,
    "no-import-assign": Severity.SERIOUS,
    "no-unused-vars": Severity.WARNING,
    "no-unreachable": Severity.WARNING,
    "no-fallthrough": Severity.WARNING,
    "no-redeclare": Severity.WARNING,
    "no-empty": Severity.WARNING,
    "no-debugger": Severity.WARNING,
    "no-constant-condition": Severity.WARNING,
    "no-sparse-arrays": Severity.WARNING,
    "no-prototype-builtins": Severity.WARNING,
    "no-extra-boolean-cast": Severity.WARNING,
    "no-global-assign": Severity.WARNING,
    "no-useless-catch": Severity.WARNING,
    "no-self-assign": Severity.WARNING,
    "no-unused-labels": Severity.WARNING,
    "eqeqeq": Severity.INFO,
    "no-var": Severity.INFO,
    "prefer-const": Severity.INFO,
}


def ruff_advice(code: str | None, url: str | None, has_fix: bool) -> str | None:
    parts: list[str] = []
    if code and code in _RUFF_ADVICE:
        parts.append(_RUFF_ADVICE[code])
    if has_fix:
        parts.append("Ruff can fix this automatically: `ruff check --fix`.")
    if url:
        parts.append(f"Rule reference: {url}")
    return " ".join(parts) or None
