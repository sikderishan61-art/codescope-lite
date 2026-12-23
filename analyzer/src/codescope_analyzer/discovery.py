"""Safe, deterministic source discovery.

The analyzer only ever *reads* files. Discovery therefore enforces the read-side safety rules:
symbolic links are never followed (neither directories nor files), files are opened with
`O_NOFOLLOW`, binaries and oversized files are skipped, and every skip is recorded so the report
can say what was not analysed instead of silently dropping it.
"""

from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass
from pathlib import Path

from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.models import SkippedFile

LANGUAGE_BY_SUFFIX: dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".mts": "typescript",
    ".cts": "typescript",
}

DEFAULT_EXCLUDED_DIRS = frozenset(
    {
        ".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".nox",
        ".mypy_cache", ".ruff_cache", ".pytest_cache", "site-packages", "dist", "build",
        ".next", ".nuxt", "coverage", ".idea", ".vscode",
    }
)
_EXCLUDED_DIR_SUFFIXES = (".egg-info",)
_EXCLUDED_FILE_PATTERNS = ("*.min.js", "*.min.mjs", "*.bundle.js", "*.d.ts")
_SNIFF_BYTES = 8192


@dataclass(frozen=True, slots=True)
class SourceFile:
    path: str  # POSIX path relative to the repository root
    abs_path: Path
    language: str
    size: int

    def read_bytes(self) -> bytes:
        """Read without following a symlink that may have appeared after discovery."""
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
        fd = os.open(self.abs_path, flags)
        with os.fdopen(fd, "rb") as handle:
            return handle.read()

    def read_text(self) -> str:
        return self.read_bytes().decode("utf-8", errors="replace")


@dataclass(frozen=True, slots=True)
class Discovery:
    root: Path
    files: list[SourceFile]
    skipped: list[SkippedFile]
    truncated: bool


def _matches_pattern(rel_path: str, pattern: str) -> bool:
    pattern = pattern.strip().replace("\\", "/")
    if not pattern:
        return False
    if "/" not in pattern.strip("/"):
        name = pattern.strip("/")
        return any(fnmatch.fnmatchcase(part, name) for part in rel_path.split("/"))
    stripped = pattern.strip("/")
    return (
        fnmatch.fnmatchcase(rel_path, stripped)
        or fnmatch.fnmatchcase(rel_path, stripped + "/*")
        or rel_path.startswith(stripped + "/")
    )


def is_excluded(rel_path: str, patterns: tuple[str, ...]) -> bool:
    return any(_matches_pattern(rel_path, p) for p in patterns)


def discover_sources(root: Path, config: AnalysisConfig) -> Discovery:
    """List analysable source files below `root` (which must be a real directory)."""
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise NotADirectoryError(f"{root} is not a directory")
    root_resolved = root.resolve()

    files: list[SourceFile] = []
    skipped: list[SkippedFile] = []
    truncated = False

    for current, dirnames, filenames in os.walk(root_resolved, followlinks=False):
        current_path = Path(current)
        rel_dir = current_path.relative_to(root_resolved).as_posix()
        kept_dirs: list[str] = []
        for name in sorted(dirnames):
            rel = name if rel_dir == "." else f"{rel_dir}/{name}"
            full = current_path / name
            if full.is_symlink():
                skipped.append(SkippedFile(rel, "symbolic link (not followed)"))
            elif name in DEFAULT_EXCLUDED_DIRS or name.endswith(_EXCLUDED_DIR_SUFFIXES):
                continue
            elif is_excluded(rel, config.exclude_patterns):
                continue
            else:
                kept_dirs.append(name)
        dirnames[:] = kept_dirs

        for name in sorted(filenames):
            suffix = Path(name).suffix.lower()
            language = LANGUAGE_BY_SUFFIX.get(suffix)
            if language is None:
                continue
            rel = name if rel_dir == "." else f"{rel_dir}/{name}"
            if any(fnmatch.fnmatchcase(name, p) for p in _EXCLUDED_FILE_PATTERNS):
                continue
            if is_excluded(rel, config.exclude_patterns):
                continue
            full = current_path / name
            if full.is_symlink():
                skipped.append(SkippedFile(rel, "symbolic link (not followed)"))
                continue
            try:
                stat = full.lstat()
            except OSError as exc:
                skipped.append(SkippedFile(rel, f"unreadable: {exc.strerror or exc}"))
                continue
            if not _is_regular(stat.st_mode):
                skipped.append(SkippedFile(rel, "not a regular file"))
                continue
            if stat.st_size > config.max_file_bytes:
                skipped.append(
                    SkippedFile(rel, f"larger than {config.max_file_bytes} bytes ({stat.st_size})")
                )
                continue
            candidate = SourceFile(rel, full, language, stat.st_size)
            try:
                with open(full, "rb") as handle:
                    head = handle.read(_SNIFF_BYTES)
            except OSError as exc:
                skipped.append(SkippedFile(rel, f"unreadable: {exc.strerror or exc}"))
                continue
            if b"\x00" in head:
                skipped.append(SkippedFile(rel, "binary content"))
                continue
            if len(files) >= config.max_files:
                truncated = True
                skipped.append(SkippedFile(rel, f"file limit of {config.max_files} reached"))
                continue
            files.append(candidate)

    files.sort(key=lambda f: f.path)
    return Discovery(root_resolved, files, skipped, truncated)


def _is_regular(mode: int) -> bool:
    import stat

    return stat.S_ISREG(mode)
