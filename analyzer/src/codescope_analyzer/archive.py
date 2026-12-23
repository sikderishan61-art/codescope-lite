"""Safe extraction of uploaded repository archives (zip, tar, tar.gz, tar.bz2, tar.xz).

Nothing inside an archive is executed. Extraction defends against the usual archive attacks:
path traversal ("zip slip"), absolute paths, symlinks/hardlinks/devices, decompression bombs
(sizes are measured while streaming, never trusted from headers), and runaway entry counts.
Extracted files never receive execute permission.
"""

from __future__ import annotations

import os
import shutil
import tarfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from codescope_analyzer.models import SkippedFile


class ArchiveError(ValueError):
    """The archive is unreadable, unsupported, or exceeds a safety limit."""


@dataclass(frozen=True, slots=True)
class ExtractionLimits:
    max_total_bytes: int = 200 * 1024 * 1024
    max_file_bytes: int = 50 * 1024 * 1024
    max_entries: int = 50_000


@dataclass(slots=True)
class ExtractionReport:
    files: int = 0
    total_bytes: int = 0
    skipped: list[SkippedFile] = field(default_factory=list)


def detect_format(path: Path) -> str:
    """Identify the archive type from magic bytes (the file name is not trusted)."""
    with open(path, "rb") as handle:
        head = handle.read(8)
    if head.startswith(b"PK\x03\x04") or head.startswith(b"PK\x05\x06"):
        return "zip"
    if head.startswith((b"\x1f\x8b", b"BZh", b"\xfd7zXZ")):
        return "tar"
    with open(path, "rb") as handle:
        handle.seek(257)
        if handle.read(5) == b"ustar":
            return "tar"
    raise ArchiveError("Unsupported archive. Upload a .zip, .tar, .tar.gz, .tar.bz2 or .tar.xz file.")


def _safe_relative(name: str) -> PurePosixPath | None:
    """Return a normalised relative path, or None if the name could escape the target."""
    normalised = name.replace("\\", "/")
    if not normalised or normalised.startswith("/") or "\x00" in normalised:
        return None
    if len(normalised) >= 2 and normalised[1] == ":":  # drive letter
        return None
    parts = [p for p in normalised.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        return None
    return PurePosixPath(*parts)


class _Budget:
    def __init__(self, limits: ExtractionLimits) -> None:
        self.limits = limits
        self.entries = 0
        self.total = 0

    def entry(self) -> None:
        self.entries += 1
        if self.entries > self.limits.max_entries:
            raise ArchiveError(f"Archive has more than {self.limits.max_entries} entries.")

    def copy(self, source, target_path: Path) -> int:  # noqa: ANN001 - file-like
        written = 0
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(target_path, flags, 0o644)
        with os.fdopen(fd, "wb") as out:
            while chunk := source.read(1024 * 256):
                written += len(chunk)
                self.total += len(chunk)
                if written > self.limits.max_file_bytes:
                    raise ArchiveError("An archive entry exceeds the per-file size limit.")
                if self.total > self.limits.max_total_bytes:
                    raise ArchiveError("Archive expands beyond the total size limit.")
                out.write(chunk)
        return written


def extract_archive(
    archive: Path, destination: Path, limits: ExtractionLimits | None = None
) -> ExtractionReport:
    """Extract `archive` into the (new or empty) directory `destination`."""
    limits = limits or ExtractionLimits()
    kind = detect_format(archive)
    destination.mkdir(parents=True, exist_ok=True)
    if any(destination.iterdir()):
        raise ArchiveError("Extraction target must be empty.")
    report = ExtractionReport()
    budget = _Budget(limits)
    try:
        if kind == "zip":
            _extract_zip(archive, destination, budget, report)
        else:
            _extract_tar(archive, destination, budget, report)
    except ArchiveError:
        shutil.rmtree(destination, ignore_errors=True)
        raise
    except (zipfile.BadZipFile, tarfile.TarError, EOFError, OSError, RuntimeError) as exc:
        shutil.rmtree(destination, ignore_errors=True)
        raise ArchiveError(f"Archive could not be read: {exc}") from exc
    report.total_bytes = budget.total
    return report


def _place(destination: Path, rel: PurePosixPath) -> Path:
    target = destination.joinpath(*rel.parts)
    resolved_parent = target.parent.resolve()
    if destination.resolve() not in (resolved_parent, *resolved_parent.parents):
        raise ArchiveError(f"Unsafe path in archive: {rel}")
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def _extract_zip(archive: Path, destination: Path, budget: _Budget, report: ExtractionReport) -> None:
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            budget.entry()
            rel = _safe_relative(info.filename)
            if rel is None:
                raise ArchiveError(f"Unsafe path in archive: {info.filename!r}")
            if info.is_dir():
                continue
            mode = (info.external_attr >> 16) & 0o170000
            if mode in (0o120000, 0o060000, 0o020000, 0o010000, 0o140000):
                report.skipped.append(SkippedFile(rel.as_posix(), "link or special file (not extracted)"))
                continue
            target = _place(destination, rel)
            if target.exists() or target.is_symlink():
                raise ArchiveError(f"Duplicate entry in archive: {rel}")
            with zf.open(info) as source:
                budget.copy(source, target)
            report.files += 1


def _extract_tar(archive: Path, destination: Path, budget: _Budget, report: ExtractionReport) -> None:
    with tarfile.open(archive, mode="r:*") as tf:
        for member in tf:
            budget.entry()
            rel = _safe_relative(member.name)
            if rel is None:
                raise ArchiveError(f"Unsafe path in archive: {member.name!r}")
            if member.isdir():
                continue
            if not member.isreg():
                report.skipped.append(SkippedFile(rel.as_posix(), "link or special file (not extracted)"))
                continue
            target = _place(destination, rel)
            if target.exists() or target.is_symlink():
                raise ArchiveError(f"Duplicate entry in archive: {rel}")
            source = tf.extractfile(member)
            if source is None:
                continue
            with source:
                budget.copy(source, target)
            report.files += 1
