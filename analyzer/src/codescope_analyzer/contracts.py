"""Stable contracts that every analyzer implementation must satisfy."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class AnalyzerInfo:
    """Describes the analyzer engine that is installed."""

    name: str
    version: str


@runtime_checkable
class Analyzer(Protocol):
    """Contract for a single analysis (e.g. complexity). Implemented in later phases."""

    @property
    def name(self) -> str: ...

    def analyze(self, repository_root: Path) -> object: ...
