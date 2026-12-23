"""Running external analysis tools (Ruff, ESLint) without ever running repository code.

Safety properties enforced here:
* no shell - argument vectors only;
* a scrubbed environment (no inherited `NODE_OPTIONS`, `RUFF_*`, `ESLINT_*`, proxy or credential
  variables); `HOME` points at an empty temporary directory;
* a timeout and an output-size cap on every call;
* callers pass flags that disable configuration discovery in the analysed repository.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

MAX_OUTPUT_BYTES = 50 * 1024 * 1024


class ToolTimeout(Exception):
    pass


@dataclass(frozen=True, slots=True)
class ToolRun:
    returncode: int
    stdout: str
    stderr: str


def find_executable(name: str, env_override: str | None = None) -> str | None:
    """Locate a tool: explicit override variable, the interpreter's own bin dir, then PATH."""
    if env_override:
        configured = os.environ.get(env_override)
        if configured:
            return configured if Path(configured).is_file() else None
    import sys

    local = Path(sys.executable).parent / name
    if local.is_file() and os.access(local, os.X_OK):
        return str(local)
    return shutil.which(name)


def _clean_env(home: str) -> dict[str, str]:
    keep = {"PATH", "LANG", "LC_ALL", "SYSTEMROOT", "TMPDIR"}
    env = {k: v for k, v in os.environ.items() if k in keep}
    env["HOME"] = home
    env["USERPROFILE"] = home
    env["NO_COLOR"] = "1"
    return env


def run_tool(argv: list[str], *, cwd: Path, timeout: float) -> ToolRun:
    with tempfile.TemporaryDirectory(prefix="codescope-tool-") as home:
        try:
            proc = subprocess.run(  # noqa: S603 - argv list, no shell, scrubbed env
                argv,
                cwd=cwd,
                env=_clean_env(home),
                capture_output=True,
                timeout=timeout,
                check=False,
                stdin=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired as exc:
            raise ToolTimeout(f"timed out after {timeout:.0f}s") from exc
    stdout = proc.stdout[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace")
    stderr = proc.stderr[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace")
    return ToolRun(proc.returncode, stdout, stderr)


def tool_version(executable: str, cwd: Path, timeout: float = 20.0) -> str | None:
    try:
        run = run_tool([executable, "--version"], cwd=cwd, timeout=timeout)
    except (ToolTimeout, OSError):
        return None
    text = run.stdout.strip() or run.stderr.strip()
    return text.splitlines()[0] if text else None
