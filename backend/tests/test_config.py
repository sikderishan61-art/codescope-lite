from __future__ import annotations

import pytest

from app.core.config import Settings


def test_cors_origins_are_split_and_trimmed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODESCOPE_CORS_ORIGINS", " http://a.test , http://b.test ,")
    assert Settings().cors_origin_list == ["http://a.test", "http://b.test"]


def test_invalid_environment_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODESCOPE_ENVIRONMENT", "staging-ish")
    with pytest.raises(ValueError):
        Settings()
