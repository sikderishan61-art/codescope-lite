"""Plain data structures shared by every analyzer, the scorer and the persistence layer.

Everything here is a frozen/slotted dataclass with JSON-friendly fields so results can be
stored, exported and tested without any framework.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Severity(StrEnum):
    CRITICAL = "critical"
    SERIOUS = "serious"
    WARNING = "warning"
    INFO = "info"


SEVERITY_ORDER: dict[Severity, int] = {
    Severity.CRITICAL: 0,
    Severity.SERIOUS: 1,
    Severity.WARNING: 2,
    Severity.INFO: 3,
}


class Category(StrEnum):
    COMPLEXITY = "complexity"
    MAINTAINABILITY = "maintainability"
    DUPLICATION = "duplication"
    IMPORTS = "unused-imports"
    QUALITY = "code-quality"


@dataclass(frozen=True, slots=True)
class Finding:
    """One problem at a location. `line` is None only for file-level or repo-level findings."""

    rule: str
    severity: Severity
    category: Category
    tool: str
    path: str
    line: int | None
    title: str
    message: str
    suggestion: str | None = None
    end_line: int | None = None
    column: int | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class FunctionMetric:
    path: str
    name: str
    qualname: str
    kind: str  # "function" | "method"
    line: int
    end_line: int
    loc: int
    params: int
    cyclomatic: int
    cyclomatic_rank: str
    cognitive: int
    max_nesting: int


@dataclass(frozen=True, slots=True)
class ClassMetric:
    path: str
    name: str
    line: int
    end_line: int
    loc: int
    methods: int
    cyclomatic: int


@dataclass(slots=True)
class FileMetric:
    path: str
    language: str
    size_bytes: int
    loc: int = 0  # physical lines
    sloc: int = 0  # source lines (code only)
    comment_lines: int = 0
    blank_lines: int = 0
    function_count: int = 0
    class_count: int = 0
    cyclomatic_max: int | None = None
    cyclomatic_avg: float | None = None
    cognitive_total: int | None = None
    maintainability_index: float | None = None
    maintainability_rank: str | None = None
    import_count: int | None = None
    unused_imports: int | None = None
    code_lines: int = 0  # lines that carry tokens; denominator for duplication
    duplicated_lines: int | None = None
    parse_error: str | None = None


@dataclass(frozen=True, slots=True)
class ToolStatus:
    """Outcome of one analyzer or external tool. `state` is never inferred from absence."""

    name: str
    state: str  # ok | partial | missing | failed | disabled | not_applicable
    version: str | None = None
    detail: str | None = None
    files_checked: int = 0
    files_not_checked: int = 0


@dataclass(frozen=True, slots=True)
class SkippedFile:
    path: str
    reason: str


@dataclass(slots=True)
class Stage:
    id: str
    label: str
    status: str = "pending"  # pending | running | done | failed | skipped
    duration_ms: int | None = None
    detail: str | None = None


@dataclass(frozen=True, slots=True)
class CategoryScore:
    id: str
    label: str
    weight: float
    measured: bool
    score: float | None
    effective_weight: float
    formula: str
    inputs: dict[str, Any]
    summary: str


@dataclass(frozen=True, slots=True)
class HealthScore:
    score: float | None
    grade: str | None
    categories: tuple[CategoryScore, ...]
    method: str


@dataclass(frozen=True, slots=True)
class Improvement:
    priority: int
    title: str
    detail: str
    rule: str | None
    category: Category
    locations: tuple[str, ...] = ()


@dataclass(slots=True)
class ImportEdge:
    source: str  # importing file (repo-relative path)
    target: str  # imported repository file
    line: int  # first line of the import statement that created the edge
    count: int  # number of import statements between the two files


@dataclass(slots=True)
class ImportGraph:
    """Resolved Python import edges. Only repository-internal imports are edges."""

    edges: list[ImportEdge]
    nodes: list[str]  # every Python file that was parsed
    external_modules: dict[str, int]  # top-level module name -> import statements
    stdlib_modules: list[str]  # the subset of external_modules that are standard library
    unresolved_relative: int  # relative imports that matched no repository file
    python_files: int


@dataclass(slots=True)
class AnalysisResult:
    engine_version: str
    root_name: str
    commit_sha: str | None
    branch: str | None
    config: dict[str, Any]
    files: list[FileMetric]
    functions: list[FunctionMetric]
    classes: list[ClassMetric]
    findings: list[Finding]
    tool_statuses: list[ToolStatus]
    skipped: list[SkippedFile]
    stages: list[Stage]
    health: HealthScore
    improvements: list[Improvement]
    warnings: list[str]
    duplicate_groups: int
    languages: dict[str, int]  # language -> source lines
    degraded: bool
    import_graph: ImportGraph | None = None
