# API contract expected by the Phase 2 frontend

The Phase 1 backend only serves `/health` and `/health/ready`. Everything below is what the
Phase 2 UI **already calls** (see `frontend/src/data/apiSource.ts`) and **expects back**
(TypeScript interfaces in `frontend/src/domain/types.ts`, the source of truth for field names).
Until these endpoints exist, the UI shows an honest "Not available from this backend yet" state;
it never substitutes sample data. Base path `/api/v1`. All timestamps are ISO-8601 UTC.

| Method | Path | Returns | Notes |
|--------|------|---------|-------|
| GET | `/repositories` | `Repository[]` | |
| POST | `/repositories` | `Repository` | body `NewRepositoryInput`; `409` duplicate, `422` invalid URL |
| DELETE | `/repositories/{id}` | `204` | also deletes runs and reports |
| POST | `/repositories/{id}/analyses` | `AnalysisRun` | status `queued`/`running`; `409` if one is already running |
| GET | `/repositories/{id}/analyses` | `AnalysisRun[]` | newest first, includes `stages[]` for progress |
| GET | `/repositories/{id}/analyses/{runId}` | `AnalysisRun` | `404` if unknown |
| GET | `/repositories/{id}/overview` | `Overview` | latest successful run; `409` when there is none |
| GET | `/repositories/{id}/health` | `CodeHealthReport` | same `409` rule |
| GET | `/repositories/{id}/complexity` | `ComplexityReport` | |
| GET | `/repositories/{id}/dependencies` | `DependencyGraph` | `cycles` are strongly connected groups (>1 node) |
| GET | `/repositories/{id}/architecture` | `ArchitectureReport` | |
| GET | `/repositories/{id}/reports` | `ReportSummary[]` | |
| POST | `/repositories/{id}/reports` | `ReportSummary` | body `NewReportInput`; starts as `generating` |
| GET | `{report.downloadUrl}` | file | absolute, or relative to the API base |
| GET / PUT | `/settings` | `WorkspaceSettings` | |

Behaviour the UI relies on:

- The UI polls `GET …/analyses` (1.5 s) while a repository's `status` is `analyzing`, and
  `GET …/reports` (1.2 s) while any report is `generating`.
- `Repository.latestRunId` is `null` until a run succeeds; the UI treats that as "not analyzed"
  and does not request analysis data.
- Health scores are 0–100, higher is better; complexity numbers are plain cyclomatic/cognitive counts.
- Missing resources should be `404`, conflicts `409`, validation `422`; the message is shown to the user.

The analyzer package (`analyzer/`) will need to produce: per-function cyclomatic/cognitive complexity,
per-file maintainability index, module-level import edges, and git churn (commits in 90 days) to
fill these shapes. Architecture layers/rules are a UI-side convention today (fixtures define five
default layers); the real source of layer assignments is an open design question.


## Phase 3 status (implemented)

Implemented by the backend: repositories CRUD, `POST /repositories/upload?name=` (raw archive body),
`POST/GET /repositories/{id}/analyses`, `overview`, `health`, `complexity`, `findings` (filters + paging)
and `/settings`. Local-path sources must be absolute and inside `CODESCOPE_LOCAL_ROOTS`; remote URLs
return 422. Unmeasured values are `null`, never `0`. **Not implemented (404 by design):** `dependencies`,
`architecture`, `reports`. There is no authentication: run on localhost only. The analyzer package now
supplies per-function cyclomatic/cognitive complexity and per-file MI; module import edges and git churn are
still missing.
