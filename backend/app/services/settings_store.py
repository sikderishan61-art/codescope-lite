"""Workspace settings persisted in SQLite (single JSON document)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import SettingRow
from app.schemas.analysis import WorkspaceSettings

_KEY = "workspace"
DEFAULTS = {
    "analysis": {"complexityThreshold": 10, "excludePatterns": [], "schedule": "off", "analyzeOnPush": False},
    "notifications": {"regressionAlerts": True, "weeklyDigest": False},
}


def load_settings(session: Session) -> WorkspaceSettings:
    row = session.get(SettingRow, _KEY)
    return WorkspaceSettings.model_validate(row.value if row else DEFAULTS)


def save_settings(session: Session, settings: WorkspaceSettings) -> WorkspaceSettings:
    value = settings.model_dump(by_alias=True)
    row = session.get(SettingRow, _KEY)
    if row is None:
        session.add(SettingRow(key=_KEY, value=value))
    else:
        row.value = value
    session.commit()
    return settings
