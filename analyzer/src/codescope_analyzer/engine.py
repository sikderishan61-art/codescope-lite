"""Orchestrates discovery, the four analyzers, scoring and suggestions.

`analyze_directory` is the single entry point. It only reads files; see `docs/analysis-engine.md`
for the safety model.
"""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from codescope_analyzer import __version__
from codescope_analyzer.analyzers import complexity as cx
from codescope_analyzer.analyzers.depgraph import build_import_graph
from codescope_analyzer.analyzers.duplicates import detect_duplicates
from codescope_analyzer.analyzers.imports import analyze_imports
from codescope_analyzer.analyzers.quality import run_eslint, run_ruff
from codescope_analyzer.analyzers.tokenizers import tokenize_js
from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.discovery import SourceFile, discover_sources
from codescope_analyzer.improvements import build_improvements
from codescope_analyzer.models import (
    SEVERITY_ORDER,
    AnalysisResult,
    ClassMetric,
    FileMetric,
    Finding,
    FunctionMetric,
    SkippedFile,
    Stage,
    ToolStatus,
)
from codescope_analyzer.scoring import compute_health
from codescope_analyzer.vcs import read_git_info

ProgressCallback = Callable[[list[Stage]], None]

STAGE_DEFS = (
    ("discover", "Discover source files"),
    ("complexity", "Complexity and maintainability"),
    ("imports", "Unused imports"),
    ("duplicates", "Duplicate code"),
    ("quality", "Lint (Ruff, ESLint)"),
    ("score", "Score and suggestions"),
)


class NoSourceFilesError(Exception):
    """The directory contains no analysable Python/JavaScript/TypeScript files."""


class _Stages:
    def __init__(self, callback: ProgressCallback | None) -> None:
        self.items = [Stage(i, label) for i, label in STAGE_DEFS]
        self._callback = callback
        self._started: dict[str, float] = {}

    def _emit(self) -> None:
        if self._callback:
            self._callback([Stage(s.id, s.label, s.status, s.duration_ms, s.detail) for s in self.items])

    def start(self, stage_id: str) -> None:
        self._started[stage_id] = time.perf_counter()
        self._get(stage_id).status = "running"
        self._emit()

    def finish(self, stage_id: str, detail: str | None = None, status: str = "done") -> None:
        stage = self._get(stage_id)
        stage.status = status
        stage.duration_ms = int((time.perf_counter() - self._started.get(stage_id, time.perf_counter())) * 1000)
        stage.detail = detail
        self._emit()

    def fail_running(self, detail: str) -> None:
        for stage in self.items:
            if stage.status == "running":
                self.finish(stage.id, detail, "failed")

    def _get(self, stage_id: str) -> Stage:
        return next(s for s in self.items if s.id == stage_id)


def _basic_metrics(metric: FileMetric, text: str) -> None:
    lines = text.splitlines()
    metric.loc = len(lines)
    metric.blank_lines = sum(1 for line in lines if not line.strip())
    tokens = tokenize_js(text)
    code_lines = len({t.line for t in tokens})
    metric.sloc = code_lines
    metric.code_lines = code_lines
    metric.comment_lines = max(0, metric.loc - metric.blank_lines - code_lines)


def analyze_directory(
    root: Path,
    config: AnalysisConfig | None = None,
    progress: ProgressCallback | None = None,
) -> AnalysisResult:
    config = config or AnalysisConfig()
    stages = _Stages(progress)
    warnings: list[str] = []
    findings: list[Finding] = []
    functions: list[FunctionMetric] = []
    classes: list[ClassMetric] = []

    # -- discovery -----------------------------------------------------------------------
    stages.start("discover")
    discovery = discover_sources(root, config)
    skipped: list[SkippedFile] = list(discovery.skipped)
    if discovery.truncated:
        warnings.append(f"Only the first {config.max_files} files were analysed; the rest were skipped.")
    if not discovery.files:
        stages.finish("discover", "No Python, JavaScript or TypeScript files found.", "failed")
        raise NoSourceFilesError("No Python, JavaScript or TypeScript source files were found to analyse.")
    git = read_git_info(discovery.root)
    counts = Counter(f.language for f in discovery.files)
    stages.finish("discover", ", ".join(f"{n} {lang}" for lang, n in sorted(counts.items())))

    metrics: dict[str, FileMetric] = {f.path: FileMetric(f.path, f.language, f.size) for f in discovery.files}
    texts_unreadable: set[str] = set()

    def read(source: SourceFile) -> str | None:
        try:
            return source.read_text()
        except OSError as exc:
            if source.path not in texts_unreadable:
                texts_unreadable.add(source.path)
                skipped.append(SkippedFile(source.path, f"unreadable: {exc.strerror or exc}"))
            return None

    # -- complexity + imports (share one parse per file) ----------------------------------------
    import ast

    trees: dict[str, ast.Module] = {}
    stages.start("complexity")
    parse_failed: set[str] = set()
    for source in discovery.files:
        text = read(source)
        if text is None:
            continue
        metric = metrics[source.path]
        if source.language == "python":
            try:
                tree = cx.parse_python(text)
            except (SyntaxError, ValueError, RecursionError, MemoryError):
                tree = None
            result = cx.analyze_python_file(source.path, text, metric, config, tree)
            if tree is not None and metric.parse_error is None:
                trees[source.path] = tree
            else:
                parse_failed.add(source.path)
            functions.extend(result.functions)
            classes.extend(result.classes)
            findings.extend(result.findings)
            metric.code_lines = metric.sloc
        else:
            _basic_metrics(metric, text)
    py_ok = sum(1 for p in trees)
    stages.finish(
        "complexity",
        f"{len(functions)} functions, {len(classes)} classes in {py_ok} Python files"
        + (f"; {len(parse_failed)} unparsable" if parse_failed else "")
        + ("; JavaScript/TypeScript complexity is not measured" if any(f.language != "python" for f in discovery.files) else ""),
    )

    stages.start("imports")
    unused_total = 0
    for path, tree in trees.items():
        res = analyze_imports(path, tree)
        metrics[path].import_count = res.total_imports
        metrics[path].unused_imports = res.unused
        unused_total += res.unused
        findings.extend(res.findings)
    import_graph = build_import_graph(trees)
    stages.finish(
        "imports",
        f"{unused_total} unused import(s) in {len(trees)} Python files; "
        f"{len(import_graph.edges)} internal import edge(s)",
    )

    # -- duplicates -----------------------------------------------------------------------------
    stages.start("duplicates")
    dup_sources: list[tuple[str, str, str]] = []
    for source in discovery.files:
        if source.path in texts_unreadable:
            continue
        text = read(source)
        if text is not None:
            dup_sources.append((source.path, source.language, text))
    dup = detect_duplicates(dup_sources, config)
    findings.extend(dup.findings)
    for path, metric in metrics.items():
        if path in dup.code_units:
            metric.duplicated_lines = dup.duplicated_units.get(path, 0)
            metric.code_lines = dup.code_units[path]
    for path, reason in dup.skipped.items():
        warnings.append(f"Duplicate detection skipped {path}: {reason}.")
    stages.finish("duplicates", f"{len(dup.groups)} duplicate group(s) at >= {config.duplicate_min_lines} lines")

    # -- external quality tools --------------------------------------------------------------
    stages.start("quality")
    tool_statuses: list[ToolStatus] = []
    ruff_findings, ruff_status = run_ruff(discovery.root, discovery.files, config, parse_failed)
    eslint_findings, eslint_status = run_eslint(discovery.root, discovery.files, config)
    findings.extend(ruff_findings)
    findings.extend(eslint_findings)
    tool_statuses.extend([ruff_status, eslint_status])
    degraded = False
    for status in tool_statuses:
        if status.state in ("missing", "failed", "partial"):
            degraded = True
            warnings.append(f"{status.name}: {status.state} - {status.detail}")
    stages.finish(
        "quality",
        "; ".join(f"{s.name}: {s.state}" for s in tool_statuses),
        "failed" if any(s.state in ("missing", "failed") for s in tool_statuses) else "done",
    )

    # -- scoring --------------------------------------------------------------------------
    stages.start("score")
    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.path, f.line or 0, f.rule))
    file_list = sorted(metrics.values(), key=lambda m: m.path)
    health = compute_health(
        file_list, functions, findings, tool_statuses, config,
        duplicated_units=sum(dup.duplicated_units.values()),
        code_units=sum(dup.code_units.values()),
    )
    improvements = build_improvements(findings)
    if any(not c.measured for c in health.categories):
        degraded = True
    languages: Counter[str] = Counter()
    for metric in file_list:
        languages[metric.language] += metric.sloc
    stages.finish("score", f"score {health.score} ({health.grade})" if health.score is not None else "not scored")

    return AnalysisResult(
        engine_version=__version__,
        root_name=discovery.root.name,
        commit_sha=git.commit,
        branch=git.branch,
        config=config.to_dict(),
        files=file_list,
        functions=functions,
        classes=classes,
        findings=findings,
        tool_statuses=tool_statuses,
        skipped=skipped,
        stages=stages.items,
        health=health,
        improvements=improvements,
        warnings=warnings,
        duplicate_groups=len(dup.groups),
        languages=dict(languages),
        degraded=degraded,
        import_graph=import_graph,
    )
