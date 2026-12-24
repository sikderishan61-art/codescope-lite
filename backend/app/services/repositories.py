"""Repository registration. Sources are a local directory or an uploaded archive snapshot.

Remote URLs are not fetched in this phase; registering one is rejected with an explanation
rather than creating an entry that could never be analysed.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import RepositoryRow
from codescope_analyzer.archive import ArchiveError, extract_archive


class RegistrationError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def ensure_allowed_local_path(settings: Settings, raw: str) -> Path:
    """Resolve and validate a local directory; raises RegistrationError(422)."""
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        raise RegistrationError(422, "Enter an absolute directory path on the machine running the backend.")
    try:
        resolved = candidate.resolve(strict=True)
    except (OSError, RuntimeError):
        raise RegistrationError(422, f"Directory not found: {raw}") from None
    if not resolved.is_dir():
        raise RegistrationError(422, f"Not a directory: {raw}")
    roots = [Path(r).resolve() for r in settings.local_root_list]
    if roots:
        if not any(resolved == r or r in resolved.parents for r in roots):
            raise RegistrationError(422, "That directory is outside CODESCOPE_LOCAL_ROOTS.")
    elif settings.environment != "development":
        raise RegistrationError(
            422, "Local paths are disabled. Set CODESCOPE_LOCAL_ROOTS or upload an archive instead."
        )
    return resolved


def register_path(session: Session, settings: Settings, raw: str, branch: str | None) -> RepositoryRow:
    raw = raw.strip()
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", raw) or raw.startswith("git@"):
        raise RegistrationError(
            422,
            "Remote repositories cannot be fetched yet. Enter an absolute local directory path "
            "or upload an archive (.zip, .tar.gz).",
        )
    resolved = ensure_allowed_local_path(settings, raw)
    url = str(resolved)
    if session.scalar(select(RepositoryRow).where(RepositoryRow.url == url)):
        raise RegistrationError(409, "This directory is already registered.")
    repo = RepositoryRow(
        id=new_id("repo"), name=f"local/{resolved.name or 'root'}", provider="local", url=url,
        source_kind="path", source_path=url, default_branch=(branch or None),
    )
    session.add(repo)
    session.commit()
    return repo


def _safe_name(filename: str) -> str:
    stem = re.sub(r"(\.tar\.(gz|bz2|xz)|\.tgz|\.zip|\.tar)$", "", Path(filename or "upload").name, flags=re.I)
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-.")
    return (cleaned or "upload")[:80]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def register_upload(session: Session, settings: Settings, filename: str, archive: Path) -> RepositoryRow:
    """Extract an uploaded archive into a private workspace and register it.

    Whatever happens, no half-registered workspace is left behind: on any failure the repository's
    workspace directory is removed again.
    """
    url = f"upload:{_safe_name(filename)}:{_sha256(archive)[:12]}"
    if session.scalar(select(RepositoryRow).where(RepositoryRow.url == url)):
        raise RegistrationError(409, "This exact archive was already uploaded.")
    repo_id = new_id("repo")
    base = Path(settings.workspace_dir).resolve()
    repo_dir = base / repo_id
    workspace = repo_dir / "src"
    try:
        try:
            report = extract_archive(archive, workspace)
        except ArchiveError as exc:
            raise RegistrationError(422, str(exc)) from exc
        if report.files == 0:
            raise RegistrationError(422, "The archive contains no files.")
        entries = list(workspace.iterdir())
        root = entries[0] if len(entries) == 1 and entries[0].is_dir() else workspace
        repo = RepositoryRow(
            id=repo_id, name=f"upload/{_safe_name(filename)}", provider="local", url=url,
            source_kind="upload", source_path=str(root), default_branch=None,
        )
        session.add(repo)
        try:
            session.commit()
        except IntegrityError:  # the same archive was registered concurrently
            session.rollback()
            raise RegistrationError(409, "This exact archive was already uploaded.") from None
    except BaseException:
        shutil.rmtree(repo_dir, ignore_errors=True)
        raise
    return repo


def delete_repository(session: Session, settings: Settings, repo: RepositoryRow) -> None:
    workspace = Path(settings.workspace_dir).resolve() / repo.id
    kind = repo.source_kind
    session.delete(repo)
    session.commit()
    if kind == "upload" and workspace.parent == Path(settings.workspace_dir).resolve():
        shutil.rmtree(workspace, ignore_errors=True)
