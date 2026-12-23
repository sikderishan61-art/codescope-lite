"""Read the current commit/branch straight from `.git` files.

The `git` binary is deliberately never invoked: a repository's own configuration can name
programs for git to run (for example `core.fsmonitor`), which would execute repository content.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

_SHA = re.compile(r"^[0-9a-f]{40}$")
_REF = re.compile(r"^refs/[A-Za-z0-9._/-]+$")


@dataclass(frozen=True, slots=True)
class GitInfo:
    commit: str | None
    branch: str | None


def _read_small(path: Path, limit: int = 4096) -> str | None:
    try:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(path, flags)
        with os.fdopen(fd, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read(limit).strip()
    except OSError:
        return None


def read_git_info(root: Path) -> GitInfo:
    git_dir = root / ".git"
    if git_dir.is_symlink() or not git_dir.is_dir():
        return GitInfo(None, None)
    head = _read_small(git_dir / "HEAD")
    if head is None:
        return GitInfo(None, None)
    if _SHA.match(head):
        return GitInfo(head, None)
    if not head.startswith("ref: "):
        return GitInfo(None, None)
    ref = head[5:].strip()
    if not _REF.match(ref) or ".." in ref:
        return GitInfo(None, None)
    branch = ref.removeprefix("refs/heads/") if ref.startswith("refs/heads/") else None
    value = _read_small(git_dir / ref)
    if value and _SHA.match(value):
        return GitInfo(value, branch)
    packed = _read_small(git_dir / "packed-refs", 8 * 1024 * 1024)
    if packed:
        for line in packed.splitlines():
            parts = line.split(" ")
            if len(parts) == 2 and parts[1] == ref and _SHA.match(parts[0]):
                return GitInfo(parts[0], branch)
    return GitInfo(None, branch)
