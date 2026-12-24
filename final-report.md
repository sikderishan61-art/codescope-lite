# CodeScope Lite 0.4.0: final project report (Phase 5)

## Summary

CodeScope Lite statically analyses a repository (never executing it), stores each run in SQLite, and shows the
results in a React web app and a Streamlit dashboard, with HTML, JSON and CSV report export. Phase 5 was a
quality, security, documentation and release pass. No new product features were added except the saved import
graph (analyzer 0.4.0) that the dashboard's Dependencies tab reads.

## Implemented features

- **Analyzer** (`analyzer/`): Python cyclomatic and cognitive complexity, maintainability index, unused imports,
  import graph; duplicate detection for Python and JavaScript/TypeScript; Ruff (Python) and ESLint
  (JS/TS, optional) findings; Code Health score and grade.
- **Backend** (`backend/`): FastAPI; local-folder and archive (`.zip`, `.tar.gz`) upload; background analysis;
  SQLite history (WAL); CLI `python -m app.cli analyze PATH`; health endpoints.
- **Web app** (`frontend/`): Repositories (add, upload), Analysis, Code health, Complexity, History, Settings.
- **Dashboard** (`dashboard/`): Overview, Complexity, Findings, Files, Dependencies, History and compare,
  Report and export (HTML, JSON, CSV). Read-only access to the database.
- **Release material**: MIT `LICENSE`, `CONTRIBUTING.md`, README, `requirements.txt` / `requirements-dev.txt`,
  sample repository `samples/demo-shop` (+ zip), screenshot instructions, `ruff.toml`.

## Bugs found and fixed in this phase

| Bug | Fix |
|---|---|
| Failed or empty archive uploads left extracted workspace folders on disk | Workspace removed on any failure; empty archives rejected with 422; duplicate uploads map to 409 |
| Docker frontend (nginx) would refuse uploads over 1 MB (413) | `client_max_body_size 100m` in `frontend/nginx.conf` (not run: Docker untested) |
| Dashboard rendered untrusted file paths and messages as Markdown, allowing an external image to load | `esc()` helper applied to all repository-derived text; regression test (checked to fail without the fix) |
| `charts.py` raised `TypeError` (duplicate `margin` argument) in the top-functions chart | Removed the duplicate |
| Backend tests created `backend/data/codescope.db` in the working tree | `tests/conftest.py` points the database and workspace at a temporary directory |
| Dashboard showed `None`, "+0" deltas and "not recorded" in places | Replaced with "not measured", "excluded" or a dash |

A quick fuzz of the API (negative or huge limits, invalid filters, NUL bytes, malformed JSON, missing parameters,
unknown ids) returned only 4xx responses, no 500s.

## Performance

A generated repository with 725 files (600 Python, 100 JavaScript) took about 10.1 s before and 6.2 s after
single-pass maintainability, import and graph traversals. Findings (2128) and the score (57.4) were identical.
This is one generated repository on one machine, not a general benchmark.

## Tests actually run

Main environment (Python 3.13), run at the end of this phase:

| Suite | Result |
|---|---|
| `ruff check .` | All checks passed |
| analyzer `pytest` | 92 passed |
| backend `pytest` | 43 passed (1 third-party deprecation warning from Starlette's test client) |
| dashboard `pytest` | 59 passed |
| frontend `npm test` (vitest) | 38 passed in 10 files |
| frontend `npm run typecheck`, `npm run build` | succeeded |
| analyzer `pytest` with ESLint removed from `PATH` | 88 passed, 4 skipped (ESLint-dependent), none silently treated as passing |

Earlier in this phase, from a clean copy of the release zip:

- Fresh Python 3.11 venv, `pip install -r requirements-dev.txt`: analyzer 92, backend 43, dashboard 59 passed.
- Fresh Python 3.12 venv, `pip install -r requirements.txt` (about 13 s); frontend `npm ci`, typecheck, 38 vitest tests and
  the production build all succeeded.

## Final validation (clean copy, real services)

Run against uvicorn (8000), Vite (5173) and Streamlit (8601) started from the unzipped release:

- Database and data folder auto-created after deleting `backend/data`. `/health` and `/health/ready` OK.
- Uploaded `samples/demo-shop.zip` through the web UI with a headless browser; the run finished.
- Complexity: `shipping_cost` at `shop/pricing.py:6`, cyclomatic 11, cognitive 11 (matches the sample README).
- Duplicates: `CS-DUP001` anchored at `shop/invoices.py:1`.
- Unused imports: `CS-IMP001` for `math`, `os as operating_system`, `Optional` (and not `List`).
- Also found: `ruff:E722`, `eslint:no-var` (two), `eslint:eqeqeq`. 9 findings, 6 functions, 5 files, score 51.0 (F).
- Reports exported with the dashboard's export code against the live database: JSON (9 findings, 6 functions, 5 files),
  CSV (9 rows) and HTML (no script tags, CSP present, contains the expected findings). I did not click the
  download buttons in a browser during this phase; they were browser-tested in Phase 4.
- Stopped all three servers and restarted them: the API lists the same repository and run (score 51.0, 9 findings);
  the dashboard and web app show the run again (screenshots in `docs/screenshots/release/`).
- The browser check "no console errors" **failed** by design: the React Dependencies page requests
  `/repositories/{id}/dependencies`, which the backend does not implement (404). The page shows
  "Not available from this backend yet". All 11 other browser checks passed.

## Limitations

- Docker files were not run (no daemon here): untested.
- Complexity, maintainability, unused imports and the import graph are Python only.
- TypeScript linting is partial without a TypeScript parser for ESLint; ESLint itself is optional.
- React Dependencies, Architecture and Reports pages are not backed by the API (the import graph is stored but the
  endpoint is not implemented; the dashboard shows it).
- Duplicate detection is textual; the JS/TS tokenizer is approximate. Cognitive complexity differs slightly from Sonar.
- Score is heuristic; very small repositories score harshly (the 66-line sample scores 51).
- No git history analysis, no remote git, no authentication (localhost only), no upload disk quota, no migrations.
- Schedule, push and notification settings are inactive. Dashboard is dark only.
- Windows was not tested.

## Launch instructions

See [README.md](../README.md). In short: `pip install -r requirements.txt`; `cd backend && uvicorn app.main:app`;
`cd frontend && npm ci && npm run dev`; `cd dashboard && streamlit run app.py`.
