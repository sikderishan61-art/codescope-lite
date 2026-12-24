"""Map stored analysis rows to API responses. Nothing is computed here that was not measured."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    AnalysisRunRow,
    ClassMetricRow,
    FileMetricRow,
    FindingRow,
    FunctionMetricRow,
    RepositoryRow,
)
from app.schemas import analysis as api

MAX_ISSUES = 1000
MAX_COMPLEXITY_FILES = 500
MAX_CLASSES = 200
MAX_SKIPPED = 200
_RANK_BUCKETS = (("A (1-5)", 1, 5), ("B (6-10)", 6, 10), ("C (11-20)", 11, 20),
                 ("D (21-30)", 21, 30), ("E (31-40)", 31, 40), ("F (41+)", 41, None))
_SEVERITIES = ("critical", "serious", "warning", "info")


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _iso(value: datetime) -> str:
    return iso(value) or ""


# ------------------------------------------------------------------ repositories / runs
def latest_run(session: Session, repo_id: str, *, succeeded: bool = False) -> AnalysisRunRow | None:
    stmt = select(AnalysisRunRow).where(AnalysisRunRow.repository_id == repo_id)
    if succeeded:
        stmt = stmt.where(AnalysisRunRow.status == "succeeded")
    return session.scalar(stmt.order_by(AnalysisRunRow.started_at.desc(), AnalysisRunRow.id.desc()).limit(1))


def present_run(run: AnalysisRunRow) -> api.AnalysisRun:
    return api.AnalysisRun(
        id=run.id, repository_id=run.repository_id, status=run.status, trigger=run.trigger,  # type: ignore[arg-type]
        branch=run.branch, commit_sha=run.commit_sha, started_at=_iso(run.started_at),
        finished_at=iso(run.finished_at), duration_ms=run.duration_ms, health_score=run.health_score,
        files_analyzed=run.files_analyzed, loc=run.loc, issues_found=run.issues_found,
        error_message=run.error_message,
        stages=[api.AnalysisStage(**s) for s in run.stages],
        tool_statuses=[api.ToolStatus(**t) for t in run.tool_statuses],
        warnings=list(run.warnings), degraded=run.degraded, engine_version=run.engine_version,
    )


def present_repository(session: Session, repo: RepositoryRow) -> api.Repository:
    newest = latest_run(session, repo.id)
    good = latest_run(session, repo.id, succeeded=True)
    if newest is None:
        status = "never_analyzed"
    elif newest.status in ("queued", "running"):
        status = "analyzing"
    elif newest.status == "succeeded":
        status = "analyzed"
    else:
        status = "failed"
    languages: list[api.LanguageShare] = []
    if good is not None:
        languages = [api.LanguageShare(language=k, loc=v) for k, v in sorted(good.languages.items(), key=lambda kv: -kv[1])]
    return api.Repository(
        id=repo.id, name=repo.name, provider=repo.provider,  # type: ignore[arg-type]
        url=repo.url, default_branch=repo.default_branch,
        primary_language=languages[0].language if languages else None, languages=languages,
        added_at=_iso(repo.added_at), status=status,  # type: ignore[arg-type]
        last_analyzed_at=iso(good.finished_at) if good else None,
        latest_run_id=good.id if good else None,
        health_score=good.health_score if good else None,
        file_count=good.files_analyzed if good else None, loc=good.loc if good else None,
    )


# ------------------------------------------------------------------------ shared pieces
def _limitations(session: Session, run: AnalysisRunRow) -> list[str]:
    notes: list[str] = []
    counts = dict(session.execute(
        select(FileMetricRow.language, func.count()).where(FileMetricRow.run_id == run.id).group_by(FileMetricRow.language)
    ).all())
    js_ts = counts.get("javascript", 0) + counts.get("typescript", 0)
    if js_ts:
        notes.append(
            f"{js_ts} JavaScript/TypeScript file(s): complexity, maintainability and unused-import "
            "analysis cover Python only; these files get duplicate detection and ESLint only."
        )
    broken = session.scalar(select(func.count()).select_from(FileMetricRow).where(
        FileMetricRow.run_id == run.id, FileMetricRow.parse_error.is_not(None))) or 0
    if broken:
        notes.append(f"{broken} Python file(s) could not be parsed and have no complexity or import metrics.")
    skipped = len(run.skipped)
    if skipped:
        notes.append(f"{skipped} file(s) were skipped (symlinks, binaries, oversize or limits); see the skipped list.")
    notes.append(
        "Dependency graphs, architecture rules and git churn are not collected in this version; "
        "the pages that need them stay unavailable."
    )
    return notes


def _metrics(session: Session, run: AnalysisRunRow) -> api.OverviewMetrics:
    avg_cc = session.scalar(select(func.avg(FunctionMetricRow.cyclomatic)).where(FunctionMetricRow.run_id == run.id))
    rows = session.execute(
        select(FileMetricRow.sloc, FileMetricRow.maintainability_index).where(
            FileMetricRow.run_id == run.id, FileMetricRow.language == "python",
            FileMetricRow.maintainability_index.is_not(None), FileMetricRow.sloc > 0)
    ).all()
    weight = sum(r[0] for r in rows)
    mi = sum(r[0] * r[1] for r in rows) / weight if weight else None
    return api.OverviewMetrics(
        loc=run.loc or 0, files=run.files_analyzed or 0,
        avg_cyclomatic=round(avg_cc, 2) if avg_cc is not None else None,
        maintainability_index=round(mi, 1) if mi is not None else None,
        circular_dependencies=None, architecture_violations=None, open_issues=run.issues_found or 0,
    )


def _severity_counts(session: Session, run_id: str) -> dict[str, int]:
    found = dict(session.execute(select(FindingRow.severity, func.count()).where(FindingRow.run_id == run_id)
                                 .group_by(FindingRow.severity)).all())
    return {s: int(found.get(s, 0)) for s in _SEVERITIES}


def _trend(session: Session, repo_id: str) -> list[api.TimePoint]:
    rows = session.scalars(
        select(AnalysisRunRow).where(AnalysisRunRow.repository_id == repo_id, AnalysisRunRow.status == "succeeded")
        .order_by(AnalysisRunRow.started_at.desc()).limit(30)
    ).all()
    return [api.TimePoint(at=iso(r.finished_at) or _iso(r.started_at), value=r.health_score or 0.0) for r in reversed(rows)]


def _previous(session: Session, run: AnalysisRunRow) -> AnalysisRunRow | None:
    return session.scalar(
        select(AnalysisRunRow).where(
            AnalysisRunRow.repository_id == run.repository_id, AnalysisRunRow.status == "succeeded",
            AnalysisRunRow.started_at < run.started_at)
        .order_by(AnalysisRunRow.started_at.desc()).limit(1)
    )


# ----------------------------------------------------------------------------- overview
def present_overview(session: Session, run: AnalysisRunRow) -> api.Overview:
    prev = _previous(session, run)
    previous = None
    delta = None
    if prev is not None:
        previous = {k: v for k, v in _metrics(session, prev).model_dump(by_alias=True).items() if v is not None}
        delta = round((run.health_score or 0) - (prev.health_score or 0), 1)
    return api.Overview(
        repository_id=run.repository_id, run_id=run.id, analyzed_at=iso(run.finished_at) or _iso(run.started_at),
        commit_sha=run.commit_sha, branch=run.branch, health_score=run.health_score or 0.0, health_delta=delta,
        metrics=_metrics(session, run), previous=previous, health_trend=_trend(session, run.repository_id),
        issues_by_severity=_severity_counts(session, run.id),
        languages=[api.LanguageShare(language=k, loc=v) for k, v in sorted(run.languages.items(), key=lambda kv: -kv[1])],
        hotspots=None, limitations=_limitations(session, run), degraded=run.degraded,
    )


# ------------------------------------------------------------------------------- health
def present_issue(row: FindingRow) -> api.HealthIssue:
    return api.HealthIssue(
        id=str(row.id), rule=row.rule, severity=row.severity,  # type: ignore[arg-type]
        category_id=row.category, title=row.title, message=row.message, path=row.path, line=row.line,
        end_line=row.end_line, column=row.column, tool=row.tool, suggestion=row.suggestion, data=row.data or {},
    )


def present_health(session: Session, run: AnalysisRunRow) -> api.CodeHealthReport:
    assert run.health is not None
    total = run.issues_found or 0
    rows = session.scalars(select(FindingRow).where(FindingRow.run_id == run.id).order_by(FindingRow.seq).limit(MAX_ISSUES)).all()
    categories = [
        api.HealthCategory(
            id=c["id"], label=c["label"], score=c["score"], weight=c["weight"], effective_weight=c["effective_weight"],
            measured=c["measured"], summary=c["summary"], formula=c["formula"], inputs=c["inputs"],
        )
        for c in run.health["categories"]
    ]
    return api.CodeHealthReport(
        repository_id=run.repository_id, run_id=run.id, analyzed_at=iso(run.finished_at) or _iso(run.started_at),
        score=run.health_score or 0.0, grade=run.health_grade or "F",  # type: ignore[arg-type]
        method=run.health["method"], categories=categories, issues=[present_issue(r) for r in rows],
        issues_total=total, issues_truncated=total > len(rows),
        improvements=[api.Improvement(priority=i["priority"], title=i["title"], detail=i["detail"], rule=i["rule"],
                                      category_id=i["category"], locations=i["locations"]) for i in run.improvements],
        tool_statuses=[api.ToolStatus(**t) for t in run.tool_statuses], warnings=list(run.warnings),
        limitations=_limitations(session, run),
        skipped_files=[api.SkippedFile(**s) for s in run.skipped[:MAX_SKIPPED]], skipped_total=len(run.skipped),
        degraded=run.degraded, trend=_trend(session, run.repository_id),
    )


def list_findings(
    session: Session, run: AnalysisRunRow, *, severity: str | None, category: str | None,
    q: str | None, path: str | None, limit: int, offset: int,
) -> api.FindingsPage:
    stmt = select(FindingRow).where(FindingRow.run_id == run.id)
    if severity:
        stmt = stmt.where(FindingRow.severity == severity)
    if category:
        stmt = stmt.where(FindingRow.category == category)
    if path:
        stmt = stmt.where(FindingRow.path == path)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(func.lower(FindingRow.message).like(like) | func.lower(FindingRow.path).like(like)
                          | func.lower(FindingRow.rule).like(like))
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(stmt.order_by(FindingRow.seq).limit(limit).offset(offset)).all()
    return api.FindingsPage(run_id=run.id, total=total, items=[present_issue(r) for r in rows])


# -------------------------------------------------------------------------- complexity
def _module_name(path: str) -> str:
    parts = path.removesuffix(".py").removesuffix(".pyi").split("/")
    if parts[-1] == "__init__" and len(parts) > 1:
        parts = parts[:-1]
    return ".".join(parts)


def _percentile(values: list[int], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(pct / 100 * len(ordered)) - 1)
    return float(ordered[index])


def present_complexity(session: Session, run: AnalysisRunRow) -> api.ComplexityReport:
    threshold = int((run.config or {}).get("complexity_threshold", 10))
    cog_threshold = int((run.config or {}).get("cognitive_threshold", 15))
    functions = session.scalars(select(FunctionMetricRow).where(FunctionMetricRow.run_id == run.id)).all()
    ccs = [f.cyclomatic for f in functions]
    cogs = [f.cognitive for f in functions]
    summary = api.ComplexitySummary(
        avg_cyclomatic=round(sum(ccs) / len(ccs), 2) if ccs else 0.0,
        p90_cyclomatic=_percentile(ccs, 90), max_cyclomatic=max(ccs, default=0),
        avg_cognitive=round(sum(cogs) / len(cogs), 2) if cogs else 0.0,
        functions_over_threshold=sum(1 for c in ccs if c > threshold), total_functions=len(ccs),
    )
    distribution = [
        api.DistributionBucket(label=label, min=lo, max=hi, count=sum(1 for c in ccs if c >= lo and (hi is None or c <= hi)))
        for label, lo, hi in _RANK_BUCKETS
    ]
    by_path: dict[str, list[FunctionMetricRow]] = defaultdict(list)
    for fn in functions:
        by_path[fn.path].append(fn)
    file_rows = session.scalars(
        select(FileMetricRow).where(FileMetricRow.run_id == run.id, FileMetricRow.language == "python",
                                    FileMetricRow.parse_error.is_(None))
    ).all()
    file_rows = sorted(file_rows, key=lambda f: (-(f.cyclomatic_max or 0), f.path))
    shown = file_rows[:MAX_COMPLEXITY_FILES]
    files = [
        api.FileComplexity(
            path=f.path, module=_module_name(f.path), language=f.language, loc=f.sloc,
            function_count=f.function_count, cyclomatic_max=f.cyclomatic_max or 0, cyclomatic_avg=f.cyclomatic_avg or 0.0,
            cognitive_total=f.cognitive_total or 0, maintainability_index=f.maintainability_index,
            maintainability_rank=f.maintainability_rank, commits90d=None,
            functions=[
                api.FunctionComplexity(
                    name=fn.qualname, kind=fn.kind, line=fn.line, end_line=fn.end_line, loc=fn.loc, params=fn.params,
                    cyclomatic=fn.cyclomatic, rank=fn.cyclomatic_rank, cognitive=fn.cognitive, max_nesting=fn.max_nesting)
                for fn in sorted(by_path.get(f.path, []), key=lambda x: (-x.cyclomatic, x.line))
            ],
        )
        for f in shown
    ]
    classes = session.scalars(
        select(ClassMetricRow).where(ClassMetricRow.run_id == run.id).order_by(ClassMetricRow.cyclomatic.desc(), ClassMetricRow.path).limit(MAX_CLASSES)
    ).all()
    return api.ComplexityReport(
        repository_id=run.repository_id, run_id=run.id, analyzed_at=iso(run.finished_at) or _iso(run.started_at),
        threshold=threshold, cognitive_threshold=cog_threshold, summary=summary, distribution=distribution,
        files=files, files_total=len(file_rows), truncated=len(file_rows) > len(shown),
        classes=[api.ClassComplexity(path=c.path, name=c.name, line=c.line, loc=c.loc, methods=c.methods, cyclomatic=c.cyclomatic) for c in classes],
        limitations=[n for n in _limitations(session, run) if "Python only" in n or "could not be parsed" in n],
    )
