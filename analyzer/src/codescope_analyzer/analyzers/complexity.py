"""Complexity analyzer (Python): Radon for cyclomatic complexity and maintainability index,
the standard-library AST for cognitive complexity, nesting, parameters and function size.

Static only: the source is parsed, never imported or executed.
"""

from __future__ import annotations

import ast
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from radon.complexity import cc_rank
from radon.metrics import h_visit_ast, mi_compute, mi_rank
from radon.raw import analyze as raw_analyze
from radon.visitors import Class as RadonClass
from radon.visitors import ComplexityVisitor
from radon.visitors import Function as RadonFunction

from codescope_analyzer.analyzers.cognitive import cognitive_complexity
from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.models import (
    Category,
    ClassMetric,
    FileMetric,
    Finding,
    FunctionMetric,
    Severity,
)
from codescope_analyzer.rules import (
    CS_COGNITIVE,
    CS_CYCLOMATIC,
    CS_LONG_FUNCTION,
    CS_LOW_MI,
    CS_PARSE_ERROR,
    RULES,
)

TOOL = "codescope/radon"
_PARSE_ERRORS = (SyntaxError, ValueError, RecursionError, MemoryError)


@dataclass(slots=True)
class ComplexityResult:
    functions: list[FunctionMetric]
    classes: list[ClassMetric]
    findings: list[Finding]


def _level(value: int, threshold: int) -> Severity | None:
    """Severity ladder shared by the complexity rules: >T warning, >2T serious, >3T critical."""
    if value > 3 * threshold:
        return Severity.CRITICAL
    if value > 2 * threshold:
        return Severity.SERIOUS
    if value > threshold:
        return Severity.WARNING
    return None


def _param_count(args: ast.arguments) -> int:
    count = len(args.posonlyargs) + len(args.args) + len(args.kwonlyargs)
    count += 1 if args.vararg else 0
    count += 1 if args.kwarg else 0
    return count


def _index_functions(tree: ast.AST) -> dict[tuple[str, int], tuple[ast.FunctionDef | ast.AsyncFunctionDef, str | None]]:
    """Map (name, def-line) -> (node, enclosing class name) for every function in the file."""
    index: dict[tuple[str, int], tuple[ast.FunctionDef | ast.AsyncFunctionDef, str | None]] = {}

    def walk(node: ast.AST, owner: str | None) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                walk(child, child.name)
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                index[(child.name, child.lineno)] = (child, owner)
                walk(child, None)
            else:
                walk(child, owner)

    walk(tree, None)
    return index


def _flatten(blocks: list[RadonFunction | RadonClass]) -> tuple[list[RadonFunction], list[RadonClass]]:
    """Radon lists methods both inside their class and as top-level blocks; keep each once."""
    functions: list[RadonFunction] = []
    classes: list[RadonClass] = []
    seen: set[tuple[str, int]] = set()

    def add_function(fn: RadonFunction) -> None:
        key = (fn.name, fn.lineno)
        if key in seen:
            return
        seen.add(key)
        functions.append(fn)
        for closure in fn.closures:
            add_function(closure)

    for block in blocks:
        if isinstance(block, RadonClass):
            classes.append(block)
            for method in block.methods:
                add_function(method)
        else:
            add_function(block)
    return functions, classes


def parse_python(text: str) -> ast.Module:
    """Parse safely; the caller handles `_PARSE_ERRORS`."""
    return ast.parse(text)


def maintainability_index(tree: ast.Module, raw: Any, total_complexity: int) -> float:
    """Radon's `mi_visit(code, multi=True)` computed from data we already have.

    `mi_visit` re-parses the file and re-runs the complexity and raw-metric passes; calling Radon's own
    `mi_compute` with the same inputs gives the identical number at about half the cost per file
    (a test compares both on every sample file).
    """
    comment_lines = raw.comments + raw.multi
    comments_percent = comment_lines / float(raw.sloc) * 100 if raw.sloc != 0 else 0
    return float(mi_compute(h_visit_ast(tree).total.volume, total_complexity, raw.lloc, comments_percent))


def analyze_python_file(
    path: str, text: str, metric: FileMetric, config: AnalysisConfig, tree: ast.Module | None = None
) -> ComplexityResult:
    """Fill the complexity-related fields of `metric` and return per-function metrics/findings."""
    findings: list[Finding] = []
    try:
        tree = tree or parse_python(text)
        raw = raw_analyze(text)
        visitor = ComplexityVisitor.from_ast(tree)
        blocks = visitor.blocks
        mi = maintainability_index(tree, raw, visitor.total_complexity)
    except _PARSE_ERRORS as exc:
        reason = f"{type(exc).__name__}: {exc}"
        metric.parse_error = reason
        line = getattr(exc, "lineno", None)
        findings.append(
            Finding(
                rule=CS_PARSE_ERROR,
                severity=Severity.SERIOUS,
                category=Category.QUALITY,
                tool="codescope/ast",
                path=path,
                line=line if isinstance(line, int) else None,
                title=RULES[CS_PARSE_ERROR].title,
                message=f"Python could not parse this file ({reason}). Metrics for it are unavailable.",
                suggestion=RULES[CS_PARSE_ERROR].suggestion,
            )
        )
        return ComplexityResult([], [], findings)

    metric.loc = raw.loc
    metric.sloc = raw.sloc
    metric.comment_lines = raw.comments + raw.single_comments
    metric.blank_lines = raw.blank
    metric.maintainability_index = round(mi, 2)
    metric.maintainability_rank = mi_rank(mi)

    index = _index_functions(tree)
    radon_functions, radon_classes = _flatten(blocks)

    functions: list[FunctionMetric] = []
    for fn in radon_functions:
        entry = index.get((fn.name, fn.lineno))
        if entry is None:
            continue
        node, owner = entry
        cognitive, nesting = cognitive_complexity(node, owner)
        qualname = f"{fn.classname}.{fn.name}" if fn.classname else fn.name
        functions.append(
            FunctionMetric(
                path=path,
                name=fn.name,
                qualname=qualname,
                kind="method" if fn.is_method else "function",
                line=fn.lineno,
                end_line=fn.endline,
                loc=max(1, fn.endline - fn.lineno + 1),
                params=_param_count(node.args),
                cyclomatic=fn.complexity,
                cyclomatic_rank=cc_rank(fn.complexity),
                cognitive=cognitive,
                max_nesting=nesting,
            )
        )
    functions.sort(key=lambda f: (f.line, f.qualname))

    classes = [
        ClassMetric(
            path=path,
            name=cls.name,
            line=cls.lineno,
            end_line=cls.endline,
            loc=max(1, cls.endline - cls.lineno + 1),
            methods=len(cls.methods),
            cyclomatic=cls.complexity,
        )
        for cls in radon_classes
    ]
    classes.sort(key=lambda c: (c.line, c.name))

    metric.function_count = len(functions)
    metric.class_count = len(classes)
    if functions:
        ccs = [f.cyclomatic for f in functions]
        metric.cyclomatic_max = max(ccs)
        metric.cyclomatic_avg = round(sum(ccs) / len(ccs), 2)
        metric.cognitive_total = sum(f.cognitive for f in functions)
    else:
        metric.cyclomatic_max = None
        metric.cyclomatic_avg = None
        metric.cognitive_total = 0

    findings.extend(_function_findings(path, functions, config))
    findings.extend(_maintainability_findings(path, metric))
    return ComplexityResult(functions, classes, findings)


def _function_findings(path: str, functions: list[FunctionMetric], config: AnalysisConfig) -> list[Finding]:
    findings: list[Finding] = []
    for fn in functions:
        severity = _level(fn.cyclomatic, config.complexity_threshold)
        if severity is not None:
            findings.append(
                Finding(
                    rule=CS_CYCLOMATIC,
                    severity=severity,
                    category=Category.COMPLEXITY,
                    tool=TOOL,
                    path=path,
                    line=fn.line,
                    end_line=fn.end_line,
                    title=RULES[CS_CYCLOMATIC].title,
                    message=(
                        f"`{fn.qualname}` has cyclomatic complexity {fn.cyclomatic} "
                        f"(radon rank {fn.cyclomatic_rank}; threshold {config.complexity_threshold})."
                    ),
                    suggestion=RULES[CS_CYCLOMATIC].suggestion,
                    data={"cyclomatic": fn.cyclomatic, "function": fn.qualname},
                )
            )
        severity = _level(fn.cognitive, config.cognitive_threshold)
        if severity is not None:
            findings.append(
                Finding(
                    rule=CS_COGNITIVE,
                    severity=severity,
                    category=Category.COMPLEXITY,
                    tool="codescope/ast",
                    path=path,
                    line=fn.line,
                    end_line=fn.end_line,
                    title=RULES[CS_COGNITIVE].title,
                    message=(
                        f"`{fn.qualname}` has cognitive complexity {fn.cognitive} "
                        f"(threshold {config.cognitive_threshold}; max nesting {fn.max_nesting})."
                    ),
                    suggestion=RULES[CS_COGNITIVE].suggestion,
                    data={"cognitive": fn.cognitive, "function": fn.qualname},
                )
            )
        if fn.loc > config.max_function_lines:
            severity = Severity.WARNING if fn.loc > 2 * config.max_function_lines else Severity.INFO
            findings.append(
                Finding(
                    rule=CS_LONG_FUNCTION,
                    severity=severity,
                    category=Category.COMPLEXITY,
                    tool="codescope/ast",
                    path=path,
                    line=fn.line,
                    end_line=fn.end_line,
                    title=RULES[CS_LONG_FUNCTION].title,
                    message=(
                        f"`{fn.qualname}` spans {fn.loc} lines "
                        f"(limit {config.max_function_lines})."
                    ),
                    suggestion=RULES[CS_LONG_FUNCTION].suggestion,
                    data={"lines": fn.loc, "function": fn.qualname},
                )
            )
    return findings


def _maintainability_findings(path: str, metric: FileMetric) -> list[Finding]:
    mi = metric.maintainability_index
    if mi is None or metric.sloc == 0:
        return []
    if mi >= 20:
        return []
    severity = Severity.SERIOUS if mi < 10 else Severity.WARNING
    return [
        Finding(
            rule=CS_LOW_MI,
            severity=severity,
            category=Category.MAINTAINABILITY,
            tool=TOOL,
            path=path,
            line=None,
            title=RULES[CS_LOW_MI].title,
            message=(
                f"Maintainability index is {mi:.1f} (radon rank {metric.maintainability_rank}); "
                "radon rates 20 and above as rank A."
            ),
            suggestion=RULES[CS_LOW_MI].suggestion,
            data={"maintainability_index": mi},
        )
    ]


def distribution(functions: list[FunctionMetric]) -> dict[str, int]:
    """Radon rank histogram (A=1-5, B=6-10, C=11-20, D=21-30, E=31-40, F=41+)."""
    counts: dict[str, int] = defaultdict(int)
    for fn in functions:
        counts[fn.cyclomatic_rank] += 1
    return dict(counts)
