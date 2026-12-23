"""Analysis configuration. Every threshold used by a finding or the health score lives here."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

# Rule families enabled for Ruff. E501 (line length) and F401 (unused import) are removed on
# purpose: line length is style noise, and unused imports are owned by CodeScope's own detector.
DEFAULT_RUFF_SELECT: tuple[str, ...] = ("E", "F", "W", "B", "S")
DEFAULT_RUFF_IGNORE: tuple[str, ...] = ("E501", "F401")


@dataclass(frozen=True, slots=True)
class AnalysisConfig:
    complexity_threshold: int = 10
    cognitive_threshold: int = 15
    max_function_lines: int = 80
    duplicate_min_lines: int = 6
    duplicate_min_tokens: int = 40
    exclude_patterns: tuple[str, ...] = ()
    max_file_bytes: int = 1_000_000
    max_files: int = 20_000
    tool_timeout_seconds: float = 180.0
    run_ruff: bool = True
    run_eslint: bool = True
    ruff_select: tuple[str, ...] = DEFAULT_RUFF_SELECT
    ruff_ignore: tuple[str, ...] = DEFAULT_RUFF_IGNORE
    ruff_target_version: str = "py313"

    def __post_init__(self) -> None:
        for name in (
            "complexity_threshold",
            "cognitive_threshold",
            "max_function_lines",
            "duplicate_min_lines",
            "duplicate_min_tokens",
            "max_file_bytes",
            "max_files",
        ):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ValueError(f"{name} must be a positive integer, got {value!r}")
        if self.duplicate_min_lines < 2:
            raise ValueError("duplicate_min_lines must be at least 2")
        if self.tool_timeout_seconds <= 0:
            raise ValueError("tool_timeout_seconds must be positive")

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for key, value in data.items():
            if isinstance(value, tuple):
                data[key] = list(value)
        return data
