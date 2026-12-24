"""API shapes. They mirror `frontend/src/domain/types.ts` (the source of truth for field names)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from app.schemas.common import CamelModel

Severity = Literal["critical", "serious", "warning", "info"]
RepositoryStatus = Literal["never_analyzed", "analyzing", "analyzed", "failed"]
RunStatus = Literal["queued", "running", "succeeded", "failed", "cancelled"]


class LanguageShare(CamelModel):
    language: str
    loc: int


class Repository(CamelModel):
    id: str
    name: str
    provider: Literal["github", "gitlab", "bitbucket", "local"]
    url: str
    default_branch: str | None
    primary_language: str | None
    languages: list[LanguageShare]
    added_at: str
    status: RepositoryStatus
    last_analyzed_at: str | None
    latest_run_id: str | None
    health_score: float | None
    file_count: int | None
    loc: int | None


class NewRepositoryInput(CamelModel):
    url: str = Field(min_length=1, max_length=1024)
    default_branch: str | None = Field(default=None, max_length=255)


class AnalysisStage(CamelModel):
    id: str
    label: str
    status: Literal["pending", "running", "done", "failed", "skipped"]
    duration_ms: int | None
    detail: str | None


class ToolStatus(CamelModel):
    name: str
    state: Literal["ok", "partial", "missing", "failed", "disabled", "not_applicable"]
    version: str | None
    detail: str | None
    files_checked: int
    files_not_checked: int


class AnalysisRun(CamelModel):
    id: str
    repository_id: str
    status: RunStatus
    trigger: Literal["manual", "schedule", "push", "api"]
    branch: str | None
    commit_sha: str | None
    started_at: str
    finished_at: str | None
    duration_ms: int | None
    health_score: float | None
    files_analyzed: int | None
    loc: int | None
    issues_found: int | None
    error_message: str | None
    stages: list[AnalysisStage]
    tool_statuses: list[ToolStatus]
    warnings: list[str]
    degraded: bool
    engine_version: str | None


class TimePoint(CamelModel):
    at: str
    value: float


class OverviewMetrics(CamelModel):
    loc: int
    files: int
    avg_cyclomatic: float | None
    maintainability_index: float | None
    circular_dependencies: int | None
    architecture_violations: int | None
    open_issues: int


class Hotspot(CamelModel):
    path: str
    score: float
    commits90d: int
    cyclomatic_max: int
    loc: int


class Overview(CamelModel):
    repository_id: str
    run_id: str
    analyzed_at: str
    commit_sha: str | None
    branch: str | None
    health_score: float
    health_delta: float | None
    metrics: OverviewMetrics
    previous: dict[str, Any] | None
    health_trend: list[TimePoint]
    issues_by_severity: dict[str, int]
    languages: list[LanguageShare]
    hotspots: list[Hotspot] | None
    limitations: list[str]
    degraded: bool


class HealthCategory(CamelModel):
    id: str
    label: str
    score: float | None
    weight: float
    effective_weight: float
    measured: bool
    summary: str
    formula: str
    inputs: dict[str, Any]


class HealthIssue(CamelModel):
    id: str
    rule: str
    severity: Severity
    category_id: str
    title: str
    message: str
    path: str
    line: int | None
    end_line: int | None
    column: int | None
    tool: str
    suggestion: str | None
    data: dict[str, Any]


class Improvement(CamelModel):
    priority: int
    title: str
    detail: str
    rule: str | None
    category_id: str
    locations: list[str]


class SkippedFile(CamelModel):
    path: str
    reason: str


class CodeHealthReport(CamelModel):
    repository_id: str
    run_id: str
    analyzed_at: str
    score: float
    grade: Literal["A", "B", "C", "D", "F"]
    method: str
    categories: list[HealthCategory]
    issues: list[HealthIssue]
    issues_total: int
    issues_truncated: bool
    improvements: list[Improvement]
    tool_statuses: list[ToolStatus]
    warnings: list[str]
    limitations: list[str]
    skipped_files: list[SkippedFile]
    skipped_total: int
    degraded: bool
    trend: list[TimePoint]


class FindingsPage(CamelModel):
    run_id: str
    total: int
    items: list[HealthIssue]


class FunctionComplexity(CamelModel):
    name: str
    kind: str
    line: int
    end_line: int
    loc: int
    params: int
    cyclomatic: int
    rank: str
    cognitive: int
    max_nesting: int


class FileComplexity(CamelModel):
    path: str
    module: str
    language: str
    loc: int
    function_count: int
    cyclomatic_max: int
    cyclomatic_avg: float
    cognitive_total: int
    maintainability_index: float | None
    maintainability_rank: str | None
    commits90d: int | None
    functions: list[FunctionComplexity]


class ClassComplexity(CamelModel):
    path: str
    name: str
    line: int
    loc: int
    methods: int
    cyclomatic: int


class DistributionBucket(CamelModel):
    label: str
    min: int
    max: int | None
    count: int


class ComplexitySummary(CamelModel):
    avg_cyclomatic: float
    p90_cyclomatic: float
    max_cyclomatic: int
    avg_cognitive: float
    functions_over_threshold: int
    total_functions: int


class ComplexityReport(CamelModel):
    repository_id: str
    run_id: str
    analyzed_at: str
    threshold: int
    cognitive_threshold: int
    summary: ComplexitySummary
    distribution: list[DistributionBucket]
    files: list[FileComplexity]
    files_total: int
    truncated: bool
    classes: list[ClassComplexity]
    limitations: list[str]


class WorkspaceAnalysisSettings(CamelModel):
    complexity_threshold: int = Field(ge=1, le=100)
    exclude_patterns: list[str] = Field(max_length=100)
    schedule: Literal["off", "daily", "weekly"]
    analyze_on_push: bool


class WorkspaceNotificationSettings(CamelModel):
    regression_alerts: bool
    weekly_digest: bool


class WorkspaceSettings(CamelModel):
    analysis: WorkspaceAnalysisSettings
    notifications: WorkspaceNotificationSettings
