"""Command line: analyse a local directory and save the run to the same SQLite database the API uses.

    python -m app.cli analyze /absolute/or/relative/path

It reuses the API's services, so a run saved here appears in the web UI and the Streamlit
dashboard exactly like one started from the browser. Nothing in the analysed directory is executed.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import select

from app.core.config import get_settings
from app.db.models import AnalysisRunRow, RepositoryRow
from app.db.session import get_engine, get_session_factory, init_db
from app.services import runs
from app.services.repositories import RegistrationError, register_path


def analyze(path: str) -> int:
    settings = get_settings()
    init_db(get_engine())
    factory = get_session_factory()
    resolved = str(Path(path).expanduser().resolve())
    with factory() as session:
        repo = session.scalar(select(RepositoryRow).where(RepositoryRow.url == resolved))
        if repo is None:
            try:
                repo = register_path(session, settings, resolved, None)
            except RegistrationError as exc:
                print(f"error: {exc.message}", file=sys.stderr)
                return 2
        run = runs.create_run(session, repo)
        run_id = run.id
        name = repo.name
    runs.execute_run(factory, settings, run_id)
    with factory() as session:
        row = session.get(AnalysisRunRow, run_id)
        assert row is not None
        if row.status != "succeeded":
            print(f"error: analysis of {name} {row.status}: {row.error_message}", file=sys.stderr)
            return 1
        print(
            f"saved {row.id} for {name}: score {row.health_score} ({row.health_grade}), "
            f"{row.files_analyzed} files, {row.issues_found} findings"
            + (" [degraded: some tools or categories were not measured]" if row.degraded else "")
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("analyze", help="analyse a local directory and save the run")
    one.add_argument("path")
    args = parser.parse_args(argv)
    return analyze(args.path)


if __name__ == "__main__":
    raise SystemExit(main())
