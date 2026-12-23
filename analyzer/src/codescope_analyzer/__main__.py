"""Command line: `python -m codescope_analyzer analyze PATH [--json]`.

The command only reads the target directory. It does not need the backend or a database.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.engine import NoSourceFilesError, analyze_directory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="codescope-analyzer", description="Static analysis (read-only).")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("analyze", help="Analyse a directory")
    run.add_argument("path", type=Path)
    run.add_argument("--json", action="store_true", help="Print the full result as JSON")
    run.add_argument("--complexity-threshold", type=int, default=10)
    run.add_argument("--min-duplicate-lines", type=int, default=6)
    run.add_argument("--exclude", action="append", default=[], metavar="PATTERN")
    args = parser.parse_args(argv)

    try:
        config = AnalysisConfig(
            complexity_threshold=args.complexity_threshold,
            duplicate_min_lines=args.min_duplicate_lines,
            exclude_patterns=tuple(args.exclude),
        )
        result = analyze_directory(args.path, config)
    except (ValueError, NotADirectoryError, NoSourceFilesError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        json.dump(asdict(result), sys.stdout, indent=2, default=str)
        sys.stdout.write("\n")
        return 0

    health = result.health
    print(f"{result.root_name}: health {health.score if health.score is not None else 'not scored'}"
          f" ({health.grade or '-'}), {len(result.files)} files, {len(result.findings)} findings")
    for cat in health.categories:
        value = f"{cat.score:5.1f}" if cat.measured and cat.score is not None else "  n/a"
        print(f"  {cat.label:<16}{value}  {cat.summary}")
    for tool in result.tool_statuses:
        print(f"  tool {tool.name}: {tool.state}" + (f" - {tool.detail}" if tool.detail else ""))
    for warning in result.warnings:
        print(f"  warning: {warning}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
