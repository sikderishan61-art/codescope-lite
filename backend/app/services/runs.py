"""Creating, executing and persisting analysis runs.

The analyzer only reads the registered directory. Results are written to SQLite in one
transaction at the end of a run; progress (stages) is written as the engine reports it.
"""

from __future__ import annotations

import logging
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import (
    AnalysisRunRow,
    ClassMetricRow,
    FileMetricRow,
    FindingRow,
    FunctionMetricRow,
    ImportGraphRow,
    RepositoryRow,
    utcnow,
)
from app.services.repositories import (
    RegistrationError,
    ensure_allowed_local_path,
    new_id,
)
from app.services.settings_store import load_settings
from codescope_analyzer import AnalysisConfig, NoSourceFilesError, analyze_directory
from codescope_analyzer.models import AnalysisResult, Stage

log = logging.getLogger("codescope.runs")
ACTIVE = ("queued", "running")


class RunConflictError(Exception):
    pass


def active_run(session: Session, repo_id: str) -> AnalysisRunRow | None:
    return session.scalar(
        select(AnalysisRunRow).where(AnalysisRunRow.repository_id == repo_id, AnalysisRunRow.status.in_(ACTIVE))
    )


def create_run(session: Session, repo: RepositoryRow) -> AnalysisRunRow:
    if active_run(session, repo.id):
        raise RunConflictError("An analysis is already running for this repository.")
    run = AnalysisRunRow(
        id=new_id("run"), repository_id=repo.id, status="queued", trigger="manual",
        started_at=utcnow(), stages=[asdict(Stage(s_id, label)) for s_id, label in _stage_defs()],
    )
    session.add(run)
    session.commit()
    return run


def _stage_defs() -> list[tuple[str, str]]:
    from codescope_analyzer.engine import STAGE_DEFS

    return list(STAGE_DEFS)


def mark_interrupted_runs(factory: sessionmaker[Session]) -> int:
    """Runs left queued/running by a previous process can never finish; say so honestly."""
    with factory() as session:
        rows = session.scalars(select(AnalysisRunRow).where(AnalysisRunRow.status.in_(ACTIVE))).all()
        for row in rows:
            row.status = "failed"
            row.finished_at = utcnow()
            row.error_message = "The server stopped before this analysis finished."
        session.commit()
        return len(rows)


def _stage_dicts(stages: list[Stage]) -> list[dict]:
    return [
        {"id": s.id, "label": s.label, "status": s.status, "duration_ms": s.duration_ms, "detail": s.detail}
        for s in stages
    ]


def _fail(factory: sessionmaker[Session], run_id: str, message: str, started: float) -> None:
    with factory() as session:
        run = session.get(AnalysisRunRow, run_id)
        if run is None:
            return
        run.status = "failed"
        run.error_message = message
        run.finished_at = utcnow()
        run.duration_ms = int((time.perf_counter() - started) * 1000)
        session.commit()


def execute_run(factory: sessionmaker[Session], settings: Settings, run_id: str) -> None:
    started = time.perf_counter()
    try:
        with factory() as session:
            run = session.get(AnalysisRunRow, run_id)
            if run is None:
                return
            repo = session.get(RepositoryRow, run.repository_id)
            if repo is None:
                return
            run.status = "running"
            session.commit()
            workspace_settings = load_settings(session)
            source = Path(repo.source_path)
            kind = repo.source_kind
        if kind == "path":
            source = ensure_allowed_local_path(settings, str(source))
        config = AnalysisConfig(
            complexity_threshold=workspace_settings.analysis.complexity_threshold,
            exclude_patterns=tuple(workspace_settings.analysis.exclude_patterns),
        )

        def progress(stages: list[Stage]) -> None:
            with factory() as s:
                row = s.get(AnalysisRunRow, run_id)
                if row is not None:
                    row.stages = _stage_dicts(stages)
                    s.commit()

        result = analyze_directory(source, config, progress)
    except NoSourceFilesError as exc:
        _fail(factory, run_id, str(exc), started)
        return
    except RegistrationError as exc:
        _fail(factory, run_id, exc.message, started)
        return
    except (OSError, ValueError) as exc:
        log.exception("analysis %s failed", run_id)
        _fail(factory, run_id, f"The repository could not be read: {type(exc).__name__}.", started)
        return
    except Exception:  # noqa: BLE001 - a worker thread must never die silently
        log.exception("analysis %s crashed", run_id)
        _fail(factory, run_id, "The analysis crashed unexpectedly. See the server log for details.", started)
        return

    try:
        _persist(factory, run_id, result, started)
    except Exception:  # noqa: BLE001
        log.exception("saving results of %s failed", run_id)
        _fail(factory, run_id, "The analysis finished but its results could not be saved.", started)


def _persist(factory: sessionmaker[Session], run_id: str, result: AnalysisResult, started: float) -> None:
    with factory() as session:
        run = session.get(AnalysisRunRow, run_id)
        if run is None:
            return
        run.stages = _stage_dicts(result.stages)
        run.tool_statuses = [asdict(t) for t in result.tool_statuses]
        run.warnings = list(result.warnings)
        run.degraded = result.degraded
        run.engine_version = result.engine_version
        run.config = result.config
        run.branch = result.branch
        run.commit_sha = result.commit_sha
        run.languages = result.languages
        run.duplicate_groups = result.duplicate_groups
        run.skipped = [asdict(s) for s in result.skipped[:500]]
        run.improvements = [
            {"priority": i.priority, "title": i.title, "detail": i.detail, "rule": i.rule,
             "category": i.category.value, "locations": list(i.locations)}
            for i in result.improvements
        ]
        run.health = {
            "method": result.health.method,
            "categories": [asdict(c) for c in result.health.categories],
        }
        run.health_score = result.health.score
        run.health_grade = result.health.grade
        run.files_analyzed = len(result.files)
        run.loc = sum(f.sloc for f in result.files)
        run.issues_found = len(result.findings)

        session.add_all(FileMetricRow(run_id=run_id, **asdict(f)) for f in result.files)
        session.add_all(FunctionMetricRow(run_id=run_id, **asdict(f)) for f in result.functions)
        session.add_all(ClassMetricRow(run_id=run_id, **asdict(c)) for c in result.classes)
        session.add_all(
            FindingRow(
                run_id=run_id, seq=i, rule=f.rule, severity=f.severity.value, category=f.category.value,
                tool=f.tool, path=f.path, line=f.line, end_line=f.end_line, column=f.column,
                title=f.title, message=f.message, suggestion=f.suggestion, data=f.data,
            )
            for i, f in enumerate(result.findings)
        )

        if result.import_graph is not None:
            graph = result.import_graph
            session.add(
                ImportGraphRow(
                    run_id=run_id, edges=[asdict(e) for e in graph.edges], nodes=graph.nodes,
                    external_modules=graph.external_modules, stdlib_modules=graph.stdlib_modules,
                    unresolved_relative=graph.unresolved_relative, python_files=graph.python_files,
                )
            )

        if result.health.score is None:
            run.status = "failed"
            run.error_message = "Nothing could be measured, so no health score was produced. See tool statuses."
        else:
            run.status = "succeeded"
            run.error_message = None
        run.finished_at = datetime.now(UTC)
        run.duration_ms = int((time.perf_counter() - started) * 1000)
        session.commit()
