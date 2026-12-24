from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.models import AnalysisRunRow, RepositoryRow
from app.db.session import get_session
from app.services.presenters import latest_run

SessionDep = Annotated[Session, Depends(get_session)]


def get_repo_or_404(session: Session, repo_id: str) -> RepositoryRow:
    repo = session.get(RepositoryRow, repo_id)
    if repo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Repository not found.")
    return repo


def get_analyzed_run_or_409(session: Session, repo_id: str) -> AnalysisRunRow:
    get_repo_or_404(session, repo_id)
    run = latest_run(session, repo_id, succeeded=True)
    if run is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This repository has no successful analysis yet.")
    return run
