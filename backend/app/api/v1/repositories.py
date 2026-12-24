from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import SessionDep, get_analyzed_run_or_409, get_repo_or_404
from app.core.config import Settings, get_settings
from app.db.models import AnalysisRunRow, RepositoryRow
from app.db.session import session_factory
from app.schemas import analysis as api
from app.services import presenters, repositories, runs

router = APIRouter(prefix="/repositories", tags=["repositories"])
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _wrap(exc: repositories.RegistrationError) -> HTTPException:
    return HTTPException(exc.status_code, exc.message)


@router.get("", response_model=list[api.Repository])
def list_repositories(session: SessionDep) -> list[api.Repository]:
    rows = session.scalars(select(RepositoryRow).order_by(RepositoryRow.added_at.desc())).all()
    return [presenters.present_repository(session, r) for r in rows]


@router.post("", response_model=api.Repository, status_code=status.HTTP_201_CREATED)
def add_repository(body: api.NewRepositoryInput, session: SessionDep, settings: SettingsDep) -> api.Repository:
    try:
        repo = repositories.register_path(session, settings, body.url, body.default_branch)
    except repositories.RegistrationError as exc:
        raise _wrap(exc) from exc
    return presenters.present_repository(session, repo)


@router.post("/upload", response_model=api.Repository, status_code=status.HTTP_201_CREATED)
async def upload_repository(
    request: Request, session: SessionDep, settings: SettingsDep,
    name: Annotated[str, Query(min_length=1, max_length=200)],
) -> api.Repository:
    """Raw archive body (zip / tar / tar.gz / tar.bz2 / tar.xz). The archive is extracted, never run."""
    limit = settings.max_upload_mb * 1024 * 1024
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Upload exceeds {settings.max_upload_mb} MB.")
    with tempfile.TemporaryDirectory(prefix="codescope-upload-") as tmp:
        target = Path(tmp) / "upload.bin"
        size = 0
        with open(target, "wb") as out:
            async for chunk in request.stream():
                size += len(chunk)
                if size > limit:
                    raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Upload exceeds {settings.max_upload_mb} MB.")
                out.write(chunk)
        if size == 0:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The upload was empty.")
        try:
            repo = repositories.register_upload(session, settings, name, target)
        except repositories.RegistrationError as exc:
            raise _wrap(exc) from exc
    return presenters.present_repository(session, repo)


@router.delete("/{repo_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_repository(repo_id: str, session: SessionDep, settings: SettingsDep) -> Response:
    repo = get_repo_or_404(session, repo_id)
    if runs.active_run(session, repo_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Wait for the running analysis to finish first.")
    repositories.delete_repository(session, settings, repo)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------------------ analyses
@router.post("/{repo_id}/analyses", response_model=api.AnalysisRun, status_code=status.HTTP_202_ACCEPTED)
def start_analysis(
    repo_id: str, background: BackgroundTasks, session: SessionDep, settings: SettingsDep,
    factory: Annotated[sessionmaker[Session], Depends(session_factory)],
) -> api.AnalysisRun:
    repo = get_repo_or_404(session, repo_id)
    try:
        run = runs.create_run(session, repo)
    except runs.RunConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    background.add_task(runs.execute_run, factory, settings, run.id)
    return presenters.present_run(run)


@router.get("/{repo_id}/analyses", response_model=list[api.AnalysisRun])
def list_analyses(repo_id: str, session: SessionDep) -> list[api.AnalysisRun]:
    get_repo_or_404(session, repo_id)
    rows = session.scalars(
        select(AnalysisRunRow).where(AnalysisRunRow.repository_id == repo_id)
        .order_by(AnalysisRunRow.started_at.desc(), AnalysisRunRow.id.desc()).limit(200)
    ).all()
    return [presenters.present_run(r) for r in rows]


@router.get("/{repo_id}/analyses/{run_id}", response_model=api.AnalysisRun)
def get_analysis(repo_id: str, run_id: str, session: SessionDep) -> api.AnalysisRun:
    get_repo_or_404(session, repo_id)
    run = session.get(AnalysisRunRow, run_id)
    if run is None or run.repository_id != repo_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Analysis run not found.")
    return presenters.present_run(run)


# ---------------------------------------------------------------------------- results
@router.get("/{repo_id}/overview", response_model=api.Overview)
def overview(repo_id: str, session: SessionDep) -> api.Overview:
    return presenters.present_overview(session, get_analyzed_run_or_409(session, repo_id))


@router.get("/{repo_id}/health", response_model=api.CodeHealthReport)
def health(repo_id: str, session: SessionDep) -> api.CodeHealthReport:
    return presenters.present_health(session, get_analyzed_run_or_409(session, repo_id))


@router.get("/{repo_id}/complexity", response_model=api.ComplexityReport)
def complexity(repo_id: str, session: SessionDep) -> api.ComplexityReport:
    return presenters.present_complexity(session, get_analyzed_run_or_409(session, repo_id))


@router.get("/{repo_id}/findings", response_model=api.FindingsPage)
def findings(
    repo_id: str, session: SessionDep,
    severity: Annotated[str | None, Query(pattern="^(critical|serious|warning|info)$")] = None,
    category: Annotated[str | None, Query(max_length=32)] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    path: Annotated[str | None, Query(max_length=1024)] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> api.FindingsPage:
    run = get_analyzed_run_or_409(session, repo_id)
    return presenters.list_findings(session, run, severity=severity, category=category, q=q, path=path, limit=limit, offset=offset)
