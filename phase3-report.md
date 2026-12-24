# Phase 3 completion report: Core Static Analysis Engine

## Summary
The four analyzers, the transparent Code Health score, SQLite persistence, API and UI integration are done.
Dependency graph, architecture and reports were not touched (not Phase 3). Phase 4 was not started.

## Deviation: no Streamlit
The request said "integrate into the existing Streamlit interface", but the repository has none; its only UI is
the React app from Phase 2. I integrated into the existing React + FastAPI stack rather than add Streamlit as a
second UI and a new dependency. A thin Streamlit viewer over the same API is possible if you want it.

## Delivered
- Complexity (Radon + AST, cognitive complexity, class metrics, MI), unused imports, duplicates, Ruff and ESLint
  quality checks. Rules and score formulas: `docs/analysis-engine.md`.
- Findings with file, line, rule, description, severity, suggestion; file-level and function-level metrics;
  suggested improvements.
- Backend: analysis runs in a background task, stages stored, results in SQLite (7 tables), settings applied to runs.
- UI: Repositories (local folder / archive upload), Analysis run, Overview, Code Health (formula, inputs,
  tool statuses, drawer with duplicate locations), Complexity (functions, classes), History.
- No fake results: unmeasured values are `null` and shown as "Not measured"; fixtures only in labelled sample mode.

## Verification
| Check | Result |
|---|---|
| Analyzer pytest | 77 passed |
| Backend pytest | 32 passed |
| Frontend tsc / vitest | clean / 38 passed |
| Ruff (E,F,B,S,I) on app + analyzer src | clean |
| Live e2e (real uvicorn, SQLite, Vite, Chromium) | 25/25 checks, no page errors |
Sample repos with known expected results: `analyzer/tests/samples/` (messy_project: 14 findings, CC 12 / cognitive 11
for `branchy`, 5 unused imports at known lines, known duplicate blocks, Ruff B006/S307/E722/S110).
Screenshots: `docs/screenshots/phase3/`.

## Known limitations
- Complexity, MI and unused-import analysis are Python only. JS/TS gets duplicates and ESLint.
- TypeScript linting is partial without `@typescript-eslint/parser`, and the UI says so.
- No git churn, so hotspots are `null` ("not collected").
- Dependencies, architecture, reports endpoints not implemented (404; UI says so).
- Remote git clone unsupported (422). No authentication: localhost only.
- Schedule, analyze-on-push and notification settings are stored but inactive.
- No Alembic migrations (`create_all`).
- Duplicate detection is textual and heuristic; JS tokenizer is approximate; unused-import detection misses dynamic use.
- Cognitive complexity follows the Sonar whitepaper approximately and may differ from SonarQube.
- Do not run `ruff --fix` over `analyzer/tests/samples/` (it alters expected results).

## Handoff for the next phase
Missing data for dependencies/architecture: module import edges (the AST import pass already resolves bindings),
git churn, and a source of layer rules. Contract: `docs/api-contract.md`.
