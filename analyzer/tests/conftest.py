from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.engine import analyze_directory
from codescope_analyzer.models import AnalysisResult
from codescope_analyzer.tools import find_executable

SAMPLES = Path(__file__).parent / "samples"

needs_ruff = pytest.mark.skipif(find_executable("ruff") is None, reason="ruff is not installed")
needs_eslint = pytest.mark.skipif(find_executable("eslint") is None, reason="eslint is not installed")


@pytest.fixture(scope="session")
def clean_result() -> AnalysisResult:
    return analyze_directory(SAMPLES / "clean_project")


@pytest.fixture(scope="session")
def messy_result() -> AnalysisResult:
    return analyze_directory(SAMPLES / "messy_project")


@pytest.fixture(scope="session")
def js_result() -> AnalysisResult:
    return analyze_directory(SAMPLES / "js_project")


@pytest.fixture
def make_repo(tmp_path: Path):
    """Build a throw-away repository from {relative path: source text}."""

    def build(files: dict[str, str], name: str = "repo") -> Path:
        root = tmp_path / name
        if root.exists():
            shutil.rmtree(root)
        for rel, text in files.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        return root

    return build


def cfg(**overrides) -> AnalysisConfig:  # noqa: ANN003
    base = {"run_ruff": False, "run_eslint": False}
    base.update(overrides)
    return AnalysisConfig(**base)
