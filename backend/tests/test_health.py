from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db.session import get_session
from app.main import app as default_app


def test_liveness(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "CodeScope"


def test_readiness_reports_database_and_analyzer(client: TestClient) -> None:
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["components"]["database"]["status"] == "ok"
    assert body["components"]["analyzer"]["detail"].startswith("codescope-analyzer")


def test_readiness_returns_503_when_database_fails() -> None:
    class BrokenSession:
        def execute(self, *_: object) -> None:
            raise OperationalError("SELECT 1", {}, Exception("down"))

        def close(self) -> None: ...

    default_app.dependency_overrides[get_session] = lambda: BrokenSession()
    try:
        with TestClient(default_app) as test_client:
            response = test_client.get("/api/v1/health/ready")
    finally:
        default_app.dependency_overrides.clear()
    assert response.status_code == 503
    assert response.json()["components"]["database"]["status"] == "error"


def test_cors_allows_configured_origin(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
