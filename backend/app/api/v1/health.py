from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.config import APP_NAME, APP_VERSION, Settings, get_settings
from app.db.session import get_session
from app.schemas.health import LivenessResponse, ReadinessResponse
from app.services.health import build_readiness

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=LivenessResponse, summary="Liveness probe")
def liveness(settings: Annotated[Settings, Depends(get_settings)]) -> LivenessResponse:
    return LivenessResponse(
        status="ok", service=APP_NAME, version=APP_VERSION, environment=settings.environment
    )


@router.get("/ready", response_model=ReadinessResponse, summary="Readiness probe")
def readiness(
    response: Response, session: Annotated[Session, Depends(get_session)]
) -> ReadinessResponse:
    result = build_readiness(session)
    if result.status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result
