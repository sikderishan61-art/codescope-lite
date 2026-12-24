"""ORM models for repositories, analysis runs and their results.

Only real analyzer output is stored here. Every row of `findings`, `file_metrics`,
`function_metrics` and `class_metrics` belongs to exactly one analysis run and is deleted with it.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class RepositoryRow(Base):
    __tablename__ = "repositories"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    provider: Mapped[str] = mapped_column(String(32), default="local")
    url: Mapped[str] = mapped_column(String(1024), unique=True)
    source_kind: Mapped[str] = mapped_column(String(16))  # "path" | "upload"
    source_path: Mapped[str] = mapped_column(String(2048))
    default_branch: Mapped[str | None] = mapped_column(String(255), nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    runs: Mapped[list[AnalysisRunRow]] = relationship(
        back_populates="repository", cascade="all, delete-orphan", order_by="AnalysisRunRow.started_at.desc()"
    )


class AnalysisRunRow(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    repository_id: Mapped[str] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16))  # queued|running|succeeded|failed|cancelled
    trigger: Mapped[str] = mapped_column(String(16), default="manual")
    branch: Mapped[str | None] = mapped_column(String(255), nullable=True)
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    health_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    health_grade: Mapped[str | None] = mapped_column(String(2), nullable=True)
    files_analyzed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    loc: Mapped[int | None] = mapped_column(Integer, nullable=True)
    issues_found: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    engine_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    degraded: Mapped[bool] = mapped_column(default=False)
    stages: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    tool_statuses: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list)
    health: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    improvements: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    skipped: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    languages: Mapped[dict[str, int]] = mapped_column(JSON, default=dict)
    duplicate_groups: Mapped[int] = mapped_column(Integer, default=0)

    repository: Mapped[RepositoryRow] = relationship(back_populates="runs")


class FileMetricRow(Base):
    __tablename__ = "file_metrics"
    __table_args__ = (Index("ix_file_metrics_run_path", "run_id", "path"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"))
    path: Mapped[str] = mapped_column(String(1024))
    language: Mapped[str] = mapped_column(String(32))
    size_bytes: Mapped[int] = mapped_column(Integer)
    loc: Mapped[int] = mapped_column(Integer, default=0)
    sloc: Mapped[int] = mapped_column(Integer, default=0)
    comment_lines: Mapped[int] = mapped_column(Integer, default=0)
    blank_lines: Mapped[int] = mapped_column(Integer, default=0)
    function_count: Mapped[int] = mapped_column(Integer, default=0)
    class_count: Mapped[int] = mapped_column(Integer, default=0)
    cyclomatic_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cyclomatic_avg: Mapped[float | None] = mapped_column(Float, nullable=True)
    cognitive_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    maintainability_index: Mapped[float | None] = mapped_column(Float, nullable=True)
    maintainability_rank: Mapped[str | None] = mapped_column(String(2), nullable=True)
    import_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unused_imports: Mapped[int | None] = mapped_column(Integer, nullable=True)
    code_lines: Mapped[int] = mapped_column(Integer, default=0)
    duplicated_lines: Mapped[int | None] = mapped_column(Integer, nullable=True)
    parse_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class FunctionMetricRow(Base):
    __tablename__ = "function_metrics"
    __table_args__ = (Index("ix_function_metrics_run_path", "run_id", "path"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"))
    path: Mapped[str] = mapped_column(String(1024))
    name: Mapped[str] = mapped_column(String(255))
    qualname: Mapped[str] = mapped_column(String(512))
    kind: Mapped[str] = mapped_column(String(16))
    line: Mapped[int] = mapped_column(Integer)
    end_line: Mapped[int] = mapped_column(Integer)
    loc: Mapped[int] = mapped_column(Integer)
    params: Mapped[int] = mapped_column(Integer)
    cyclomatic: Mapped[int] = mapped_column(Integer)
    cyclomatic_rank: Mapped[str] = mapped_column(String(2))
    cognitive: Mapped[int] = mapped_column(Integer)
    max_nesting: Mapped[int] = mapped_column(Integer)


class ClassMetricRow(Base):
    __tablename__ = "class_metrics"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    path: Mapped[str] = mapped_column(String(1024))
    name: Mapped[str] = mapped_column(String(255))
    line: Mapped[int] = mapped_column(Integer)
    end_line: Mapped[int] = mapped_column(Integer)
    loc: Mapped[int] = mapped_column(Integer)
    methods: Mapped[int] = mapped_column(Integer)
    cyclomatic: Mapped[int] = mapped_column(Integer)


class FindingRow(Base):
    __tablename__ = "findings"
    __table_args__ = (
        Index("ix_findings_run_severity", "run_id", "severity"),
        Index("ix_findings_run_path", "run_id", "path"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(Integer)  # order produced by the engine (severity, path, line)
    rule: Mapped[str] = mapped_column(String(64))
    severity: Mapped[str] = mapped_column(String(16))
    category: Mapped[str] = mapped_column(String(32))
    tool: Mapped[str] = mapped_column(String(64))
    path: Mapped[str] = mapped_column(String(1024))
    line: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_line: Mapped[int | None] = mapped_column(Integer, nullable=True)
    column: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(255))
    message: Mapped[str] = mapped_column(Text)
    suggestion: Mapped[str | None] = mapped_column(Text, nullable=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class ImportGraphRow(Base):
    """Resolved Python import graph of one run. No row means it was not collected for that run
    (runs saved by engine versions before 0.4.0), which is different from "collected, no edges"."""

    __tablename__ = "import_graphs"

    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), primary_key=True)
    edges: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    nodes: Mapped[list[str]] = mapped_column(JSON, default=list)
    external_modules: Mapped[dict[str, int]] = mapped_column(JSON, default=dict)
    stdlib_modules: Mapped[list[str]] = mapped_column(JSON, default=list)
    unresolved_relative: Mapped[int] = mapped_column(Integer, default=0)
    python_files: Mapped[int] = mapped_column(Integer, default=0)


class SettingRow(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSON)
