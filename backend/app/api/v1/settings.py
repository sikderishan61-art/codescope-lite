from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import SessionDep
from app.schemas.analysis import WorkspaceSettings
from app.services.settings_store import load_settings, save_settings

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=WorkspaceSettings)
def read_settings(session: SessionDep) -> WorkspaceSettings:
    return load_settings(session)


@router.put("", response_model=WorkspaceSettings)
def write_settings(body: WorkspaceSettings, session: SessionDep) -> WorkspaceSettings:
    return save_settings(session, body)
