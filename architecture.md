# CodeScope architecture

## Components

| Component | Path | Responsibility | May depend on |
|-----------|------|----------------|---------------|
| Frontend | `frontend/` | UI. Talks to the backend over HTTP only. | Backend HTTP API |
| Backend | `backend/` | HTTP API, persistence, orchestration. | `analyzer` |
| Analyzer | `analyzer/` | Pure analysis engine: complexity, unused imports, duplicates, Ruff/ESLint results, import graph, health score. | Radon (library); Ruff and ESLint run as external tools |
| Dashboard | `dashboard/` | Streamlit + Plotly analytics and report exports. Read-only view of the SQLite database. | SQLite file written by the backend |

```
Browser ──HTTP/JSON──▶ FastAPI backend ──imports──▶ codescope_analyzer
                            │
                            └──SQLAlchemy──▶ SQLite ◀──read-only── Streamlit dashboard
```

The analyzer never imports the backend, FastAPI, SQLAlchemy, Pydantic or Streamlit. This keeps it
testable on its own and reusable as a CLI or library later.

## Backend layers (`backend/app`)

- `api/` – routers and HTTP concerns only (status codes, dependencies).
- `schemas/` – Pydantic request/response models (the API contract).
- `services/` – application logic, no HTTP types.
- `db/` – engine, session dependency, declarative `Base`. ORM tables are in `models.py`.
- `core/` – configuration (`config.py` is the only module that reads the environment) and logging.

Dependencies point inward: `api → services → db / analyzer`.

## Frontend layout (`frontend/src`)

- `app/` – composition root: providers, routes (lazy-loaded pages), app shell (sidebar, header,
  breadcrumbs, repository selector), `RepoData`/`RepoGate` (loading / empty / error handling shared by
  every repository-scoped page).
- `domain/types.ts` – TypeScript model of everything the UI shows (the proposed API contract).
- `data/` – the only place that knows where data comes from. Pages depend on the `CodeScopeData`
  interface (`data/types.ts`); `apiSource.ts` implements it over HTTP, `fixtures/` implements it with
  clearly labelled sample data. `DataProvider` picks one; `RepositoryContext` holds the selected repo.
- `features/<name>/` – one folder per page (overview, repositories, analysis, health, complexity,
  dependencies, architecture, history, reports, settings, system-status).
- `shared/ui` (buttons, cards, tables, modal, fields, states), `shared/charts` (SVG charts, no chart
  library), `shared/lib`, `shared/hooks`, `shared/theme`, `shared/api` (HTTP client).

Design tokens live in `src/index.css` (dark default, `data-theme="light"` override); chart colours
are a validated colour-blind-safe categorical palette stepped separately for each theme.

### Sample data rule

Fixtures are the *only* source of sample data. They are never the default (`VITE_DATA_SOURCE=api`),
use fictional `northwind/*` repositories, show a banner and header badge on every page while active,
and every file exported from them is stamped "SAMPLE DATA". See `docs/api-contract.md`.

## Configuration

All backend settings are `CODESCOPE_*` environment variables parsed by `core/config.py`.
Frontend settings are `VITE_*` variables read once in `shared/config/env.ts`.
Both read a single root `.env`; `.env.example` documents every key. No secrets are committed.

## API conventions

- Base path `/api/v1`.
- `GET /api/v1/health` – liveness (process is up).
- `GET /api/v1/health/ready` – readiness (database reachable, analyzer importable); `503` when degraded.

In development the Vite server proxies `/api` to the backend, so the browser sees one origin.
CORS is still configured for direct access.
