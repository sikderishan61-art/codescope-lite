"""Health-check logic, kept free of HTTP concerns."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import APP_VERSION
from app.schemas.health import ComponentStatus, ReadinessResponse
from codescope_analyzer import get_info


def check_database(session: Session) -> ComponentStatus:
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        return ComponentStatus(status="error", detail=type(exc).__name__)
    return ComponentStatus(status="ok")


def check_analyzer() -> ComponentStatus:
    info = get_info()
    return ComponentStatus(status="ok", detail=f"{info.name} {info.version}")


def build_readiness(session: Session) -> ReadinessResponse:
    components = {"database": check_database(session), "analyzer": check_analyzer()}
    overall = "ok" if all(c.status == "ok" for c in components.values()) else "error"
    return ReadinessResponse(status=overall, version=APP_VERSION, components=components)
