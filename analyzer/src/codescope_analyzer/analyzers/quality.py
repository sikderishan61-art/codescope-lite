"""Code-quality analyzer: Ruff for Python and ESLint for JavaScript/TypeScript.

Both tools run with the analysed repository's own configuration *disabled*
(`ruff --isolated`, `eslint --no-config-lookup`) and with CodeScope's fixed rule set, so results
are reproducible and no repository configuration file is ever loaded or executed.

A missing, crashing or partially-working tool is never reported as success: each tool returns a
`ToolStatus` and the engine surfaces it in the run and lowers the health-score coverage.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.discovery import SourceFile
from codescope_analyzer.models import Category, Finding, Severity, ToolStatus
from codescope_analyzer.rules import ESLINT_RULES, ruff_advice, ruff_severity
from codescope_analyzer.tools import (
    ToolTimeout,
    find_executable,
    run_tool,
    tool_version,
)

_BATCH = 200
_ESLINT_RULE_LEVELS = {rule: ("error" if sev is Severity.SERIOUS else "warn") for rule, sev in ESLINT_RULES.items()}
_TS_PARSER = "@typescript-eslint/parser"


def _relative(root: Path, filename: str) -> str | None:
    try:
        return Path(os.path.realpath(filename)).relative_to(root).as_posix()
    except ValueError:
        return None


# ------------------------------------------------------------------------------ Ruff
def run_ruff(
    root: Path, files: Sequence[SourceFile], config: AnalysisConfig, parse_failed: set[str]
) -> tuple[list[Finding], ToolStatus]:
    py_files = [f for f in files if f.language == "python"]
    if not config.run_ruff:
        return [], ToolStatus("ruff", "disabled", detail="Disabled in the analysis configuration.")
    if not py_files:
        return [], ToolStatus("ruff", "not_applicable", detail="No Python files.")
    exe = find_executable("ruff", "CODESCOPE_RUFF")
    if exe is None:
        return [], ToolStatus(
            "ruff", "missing",
            detail="The `ruff` executable was not found, so Python linting was NOT performed. "
                   "Install it with `pip install ruff` or set CODESCOPE_RUFF.",
            files_not_checked=len(py_files),
        )
    version = tool_version(exe, root)
    base = [
        exe, "check", "--isolated", "--no-cache", "--output-format", "json",
        "--target-version", config.ruff_target_version,
        "--select", ",".join(config.ruff_select),
    ]
    if config.ruff_ignore:
        base += ["--ignore", ",".join(config.ruff_ignore)]

    findings: list[Finding] = []
    checked = 0
    failures: list[str] = []
    for i in range(0, len(py_files), _BATCH):
        batch = py_files[i : i + _BATCH]
        try:
            run = run_tool(base + ["--", *(str(f.abs_path) for f in batch)], cwd=root, timeout=config.tool_timeout_seconds)
        except ToolTimeout as exc:
            failures.append(str(exc))
            continue
        except OSError as exc:
            failures.append(f"could not start: {exc}")
            continue
        if run.returncode not in (0, 1):
            failures.append((run.stderr.strip() or f"exit code {run.returncode}")[:300])
            continue
        try:
            payload = json.loads(run.stdout or "[]")
        except json.JSONDecodeError:
            failures.append("produced output that is not valid JSON")
            continue
        checked += len(batch)
        findings.extend(_ruff_findings(root, payload, parse_failed))

    if failures and checked == 0:
        state = "failed"
    elif failures:
        state = "partial"
    else:
        state = "ok"
    detail = "; ".join(dict.fromkeys(failures)) if failures else None
    return findings, ToolStatus("ruff", state, version, detail, checked, len(py_files) - checked)


def _ruff_findings(root: Path, payload: list[dict[str, Any]], parse_failed: set[str]) -> list[Finding]:
    out: list[Finding] = []
    for item in payload:
        path = _relative(root, item.get("filename", ""))
        if path is None:
            continue
        code = item.get("code")
        if code == "invalid-syntax" and path in parse_failed:
            continue  # already reported once as CS-PARSE001
        location = item.get("location") or {}
        end = item.get("end_location") or {}
        rule = f"ruff:{code or 'unknown'}"
        out.append(
            Finding(
                rule=rule,
                severity=ruff_severity(code),
                category=Category.QUALITY,
                tool="ruff",
                path=path,
                line=location.get("row"),
                end_line=end.get("row"),
                column=location.get("column"),
                title=str(item.get("name") or code or "Ruff finding").replace("-", " ").capitalize(),
                message=str(item.get("message", "")),
                suggestion=ruff_advice(code, item.get("url"), bool(item.get("fix"))),
                data={"fixable": bool(item.get("fix")), "url": item.get("url")},
            )
        )
    return out


# ---------------------------------------------------------------------------- ESLint
def _eslint_config(with_ts_parser: bool, parser_import: str | None) -> str:
    rules = json.dumps(_ESLINT_RULE_LEVELS, indent=2)
    blocks = [
        f"""  {{
    files: ["**/*.js", "**/*.jsx", "**/*.mjs"],
    languageOptions: {{ ecmaVersion: "latest", sourceType: "module",
      parserOptions: {{ ecmaFeatures: {{ jsx: true }} }} }},
    rules: {rules},
  }}""",
        f"""  {{
    files: ["**/*.cjs"],
    languageOptions: {{ ecmaVersion: "latest", sourceType: "commonjs" }},
    rules: {rules},
  }}""",
    ]
    header = ""
    if with_ts_parser and parser_import:
        header = f'import tsParser from {json.dumps(parser_import)};\n'
        blocks.append(
            f"""  {{
    files: ["**/*.ts", "**/*.tsx", "**/*.mts", "**/*.cts"],
    languageOptions: {{ parser: tsParser, ecmaVersion: "latest", sourceType: "module" }},
    rules: {rules},
  }}"""
        )
    return header + "export default [\n" + ",\n".join(blocks) + "\n];\n"


def _resolve_ts_parser(eslint_exe: str) -> str | None:
    """Find an installed @typescript-eslint/parser relative to the ESLint installation."""
    override = os.environ.get("CODESCOPE_TS_PARSER")
    if override and Path(override).exists():
        return Path(override).resolve().as_uri()
    exe = Path(os.path.realpath(eslint_exe))
    for parent in exe.parents:
        candidate = parent / "node_modules" / _TS_PARSER / "package.json"
        if candidate.is_file():
            return (candidate.parent).resolve().as_uri()
        candidate = parent / _TS_PARSER / "package.json"
        if candidate.is_file():
            return candidate.parent.resolve().as_uri()
    return None


def run_eslint(root: Path, files: Sequence[SourceFile], config: AnalysisConfig) -> tuple[list[Finding], ToolStatus]:
    js_files = [f for f in files if f.language in ("javascript", "typescript")]
    if not config.run_eslint:
        return [], ToolStatus("eslint", "disabled", detail="Disabled in the analysis configuration.")
    if not js_files:
        return [], ToolStatus("eslint", "not_applicable", detail="No JavaScript or TypeScript files.")
    exe = find_executable("eslint", "CODESCOPE_ESLINT")
    if exe is None:
        return [], ToolStatus(
            "eslint", "missing",
            detail="The `eslint` executable was not found, so JavaScript/TypeScript linting was "
                   "NOT performed. Install ESLint 9+ or set CODESCOPE_ESLINT.",
            files_not_checked=len(js_files),
        )
    version = tool_version(exe, root)
    parser = _resolve_ts_parser(exe)
    lintable = [f for f in js_files if f.language == "javascript" or parser is not None]
    ts_unchecked = len(js_files) - len(lintable)
    notes: list[str] = []
    if ts_unchecked:
        notes.append(
            f"{ts_unchecked} TypeScript file(s) were NOT linted because `{_TS_PARSER}` is not "
            "installed next to ESLint."
        )
    if not lintable:
        return [], ToolStatus("eslint", "partial", version, " ".join(notes), 0, len(js_files))

    findings: list[Finding] = []
    checked = 0
    failures: list[str] = []
    with tempfile.TemporaryDirectory(prefix="codescope-eslint-") as cfg_dir:
        cfg_path = Path(cfg_dir) / "eslint.config.mjs"
        cfg_path.write_text(_eslint_config(parser is not None, parser), encoding="utf-8")
        base = [exe, "--no-config-lookup", "--config", str(cfg_path), "--format", "json", "--no-warn-ignored"]
        for i in range(0, len(lintable), _BATCH):
            batch = lintable[i : i + _BATCH]
            try:
                run = run_tool(base + ["--", *(str(f.abs_path) for f in batch)], cwd=root, timeout=config.tool_timeout_seconds)
            except ToolTimeout as exc:
                failures.append(str(exc))
                continue
            except OSError as exc:
                failures.append(f"could not start: {exc}")
                continue
            if run.returncode not in (0, 1):
                failures.append((run.stderr.strip() or f"exit code {run.returncode}")[:300])
                continue
            try:
                payload = json.loads(run.stdout or "[]")
            except json.JSONDecodeError:
                failures.append("produced output that is not valid JSON")
                continue
            checked += len(batch)
            findings.extend(_eslint_findings(root, payload))

    notes.extend(dict.fromkeys(failures))
    if checked == 0:
        state = "failed"
    elif failures or ts_unchecked:
        state = "partial"
    else:
        state = "ok"
    return findings, ToolStatus("eslint", state, version, " ".join(notes) or None, checked, len(js_files) - checked)


_ESLINT_ADVICE = {
    "no-eval": "Avoid `eval`; parse data with JSON.parse or restructure the code.",
    "no-unused-vars": "Remove the unused binding, or prefix it with `_` if it is intentionally ignored.",
    "eqeqeq": "Use `===` / `!==` to avoid implicit type coercion.",
    "no-var": "Use `let` or `const` instead of `var`.",
    "prefer-const": "Declare variables that are never reassigned with `const`.",
    "no-debugger": "Remove the `debugger` statement before shipping.",
    "no-empty": "Handle the case or add a comment explaining why the block is empty.",
}


def _eslint_findings(root: Path, payload: list[dict[str, Any]]) -> list[Finding]:
    out: list[Finding] = []
    for entry in payload:
        path = _relative(root, entry.get("filePath", ""))
        if path is None:
            continue
        for msg in entry.get("messages", []):
            rule_id = msg.get("ruleId")
            if msg.get("fatal") or rule_id is None:
                severity, rule = Severity.SERIOUS, "eslint:parse-error"
                title = "File could not be parsed by ESLint"
                suggestion = "Fix the syntax error, or confirm the file is valid for ES modules."
            else:
                severity = ESLINT_RULES.get(rule_id, Severity.WARNING)
                rule = f"eslint:{rule_id}"
                title = rule_id.replace("-", " ").capitalize()
                suggestion = _ESLINT_ADVICE.get(rule_id, f"See https://eslint.org/docs/latest/rules/{rule_id}")
            out.append(
                Finding(
                    rule=rule,
                    severity=severity,
                    category=Category.QUALITY,
                    tool="eslint",
                    path=path,
                    line=msg.get("line"),
                    end_line=msg.get("endLine"),
                    column=msg.get("column"),
                    title=title,
                    message=re.sub(r"\s+", " ", str(msg.get("message", ""))),
                    suggestion=suggestion,
                )
            )
    return out
