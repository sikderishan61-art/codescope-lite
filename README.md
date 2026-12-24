# CodeScope Lite

CodeScope Lite is a self-hosted tool that **statically analyses a code repository** and shows what it found:
complexity, maintainability, duplicated code, unused imports and linter findings, combined into a Code Health
score. Results are saved in SQLite, browsable in a React web app and a Streamlit dashboard, and exportable as
HTML, JSON and CSV reports.

It reads code; it never runs it. Uploaded and analysed repositories are never imported, executed, built or
installed.

| React app | Streamlit dashboard |
|---|---|
| ![Complexity page](docs/screenshots/release/react-complexity.png) | ![Dashboard overview](docs/screenshots/release/dashboard-overview.png) |

The screenshots above come from analysing `samples/demo-shop.zip` with this release. More are in
[docs/screenshots/release](docs/screenshots/release); see [docs/screenshots/README.md](docs/screenshots/README.md)
to retake them.

## What it does

| Area | Python | JavaScript / TypeScript |
|---|---|---|
| Cyclomatic and cognitive complexity per function | yes | no |
| Maintainability index per file | yes | no |
| Unused imports | yes | no |
| Import graph between repository files | yes | no |
| Duplicate code blocks (textual similarity) | yes | yes |
| Linter findings | Ruff | ESLint, if installed |
| Code Health score and grade (A to F) | yes | partial (see limitations) |

Other features:

- Upload a `.zip` / `.tar.gz`, or point at a local folder.
- Analysis history in SQLite, with run-to-run comparison in the dashboard.
- Reports as a self-contained HTML file (no scripts), JSON and CSV.
- A command line mode: `python -m app.cli analyze PATH` (from `backend/`).

## Quick start

Requirements: **Python 3.11+**, **Node.js 20+** with npm. ESLint is optional.

```bash
git clone <your-fork-or-copy> codescope && cd codescope

python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt      # backend, analyzer, dashboard, Ruff

# Terminal 1: API on http://localhost:8000 (interactive docs at /docs)
cd backend && uvicorn app.main:app

# Terminal 2: web app on http://localhost:5173
cd frontend && npm ci && npm run dev

# Terminal 3 (optional): dashboard on http://localhost:8501
cd dashboard && streamlit run app.py
```

Run each `cd` from the repository root. The database is created on first start at `backend/data/codescope.db`.

### Try it with the sample repository

1. Open http://localhost:5173, go to **Repositories**, choose **Add repository**, then **Upload archive**.
2. Select `samples/demo-shop.zip`.
3. When the run finishes, open **Complexity**, **Code health** and **History**.

The sample contains known problems (one function with cyclomatic complexity 11, three unused imports, one
duplicated 9-line block, a bare `except`, and, with ESLint, `var` and `==` findings). The expected results are
listed in [samples/README.md](samples/README.md). The sample is tiny, so its score is low (51, grade F).

### Command line

```bash
cd backend
python -m app.cli analyze ../samples/demo-shop        # analyse and store in SQLite
python -m codescope_analyzer analyze ../samples/demo-shop --json   # analyse, print JSON, store nothing
```

### Optional: ESLint

JavaScript and TypeScript linting needs ESLint on `PATH` (for example `npm i -g eslint`). Without it the run is
marked **degraded**, the UI and reports say ESLint is missing, and everything else still works. TypeScript files
are linted only with ESLint's built-in parser unless a TypeScript parser is available, so some rules are partial.

## Configuration

Copy [.env.example](.env.example) to `.env` for the backend (never commit it). The main keys:

| Variable | Default | Meaning |
|---|---|---|
| `CODESCOPE_DATABASE_URL` | `sqlite:///./data/codescope.db` | Where history is stored; the dashboard reads the same file |
| `CODESCOPE_WORKSPACE_DIR` | `./data/workspaces` | Where uploaded archives are extracted |
| `CODESCOPE_LOCAL_ROOTS` | empty | Allowed folders for local repositories. Empty: any path in development, none otherwise |
| `CODESCOPE_MAX_UPLOAD_MB` | `100` | Upload size limit |
| `CODESCOPE_CORS_ORIGINS` | the Vite dev origin | Allowed browser origins |

The dashboard uses `CODESCOPE_DATABASE_URL` too, falling back to `backend/data/codescope.db`.

## Security model

- Analysis is static: files are parsed and read. Nothing from an analysed repository is imported or run, and
  `git` is not invoked.
- Archives are checked while streaming: path traversal ("zip-slip"), absolute paths, drive letters and links are
  rejected or skipped; entry counts and total sizes are capped; extracted files get no execute permission.
- Symlinks inside repositories are never followed.
- Ruff and ESLint run without a shell, with a scrubbed environment, a temporary home folder, and no
  repository-supplied configuration.
- Temporary files and failed-upload folders are removed on success and on failure.
- Reports escape all repository-derived text; the HTML report contains no scripts. The dashboard escapes
  Markdown in repository-derived text so a crafted file name cannot load external content.
- There is **no authentication**. Run it on localhost or a trusted network only.

## Tests

```bash
pip install -r requirements-dev.txt
cd analyzer  && pytest
cd backend   && pytest
cd dashboard && pytest
cd frontend  && npm test && npm run typecheck && npm run build
ruff check .
```

Test counts for this release are in [docs/final-report.md](docs/final-report.md).

## Docker

`docker-compose.yml` and Dockerfiles are included:

```bash
docker compose up --build        # web app on :8080, API on :8000
```

**These files were not run in the environment this release was prepared in (no Docker daemon was available),
so they are untested.** The local installation above is the verified path.

## Documentation

- [Architecture](docs/architecture.md), [analysis engine and scoring](docs/analysis-engine.md),
  [API contract](docs/api-contract.md), [dashboard](dashboard/README.md)
- [Final report](docs/final-report.md), with limitations and the bugs fixed in the final phase
- [Contributing](CONTRIBUTING.md), [License (MIT)](LICENSE)

## Known limitations

- Complexity, maintainability, unused imports and the import graph are **Python only**.
- The Dependencies, Architecture and Reports pages of the React app are not backed by the API and show
  "Not available from this backend yet". The dashboard provides the import graph and report exports.
- Duplicate detection is textual and heuristic; the JavaScript tokenizer is approximate.
- Cognitive complexity follows the SonarSource definition approximately.
- The Code Health score is a heuristic; very small repositories score harshly because two categories are
  per-1000-lines densities.
- No git history analysis (no churn or hotspots), and no remote git cloning.
- No authentication; no disk quota for repeated uploads; no database migrations (tables are created if missing).
- Settings for schedules, push and notifications are visible but inactive.
- The dashboard has a dark theme only.

## Troubleshooting

- **`ModuleNotFoundError: codescope_analyzer`**: install with `pip install -r requirements.txt` from the
  repository root inside the virtual environment.
- **Upload fails with 413 behind a proxy**: raise the proxy body limit above `CODESCOPE_MAX_UPLOAD_MB`.
- **Dashboard says no analyses**: analyse something first, and check both services use the same database path.
- **Run is "degraded"**: a tool such as ESLint is missing; the run details name it.

## License

MIT. See [LICENSE](LICENSE).
