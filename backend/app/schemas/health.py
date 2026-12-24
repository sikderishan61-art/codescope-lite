from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

CheckStatus = Literal["ok", "error"]


class LivenessResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str
    environment: str


class ComponentStatus(BaseModel):
    status: CheckStatus
    detail: str | None = None


class ReadinessResponse(BaseModel):
    status: CheckStatus
    version: str
    components: dict[str, ComponentStatus]
