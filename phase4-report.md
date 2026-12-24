# Phase 4 completion report: Analytics Dashboard and Reporting

Phase 5 was not started.

## Delivered
- **Streamlit + Plotly dashboard** (`dashboard/`, run `streamlit run app.py`). Seven tabs: Overview, Complexity, Findings,
  Files, Dependencies, History and compare, Report and export. Dark theme; sidebar picks repository and saved analysis.
- **The ten requested dashboard items:** repository overview, total files and lines, language distribution, complexity
  distribution (cyclomatic by Radon rank, cognitive histogram), most complex functions, duplicate findings, unused
  imports, severity breakdown, file-level health, dependency visualisation.
- **Reporting:** HTML report (self-contained, no scripts, escaped, print friendly), JSON results (`codescope.analysis/1`),
  findings CSV (also for a filtered view). Each shows the analysis timestamp (export time is separate), repository
  metadata, analyzer limitations (general plus run-specific) and recommendations.
- **History:** all saved runs per repository (including failed ones), selectable analysis, recorded-score chart, and a
  comparison of two successful runs of one repository: score and category deltas, totals, severity counts,
  new/resolved/unchanged findings, changed function complexity, files added/removed, plus caveats.
- **Real import data (the one engine change):** analyzer 0.4.0 resolves Python imports to repository files and
  stores them in a new `import_graphs` table. Older runs have no row and the UI says "not collected".
- **`python -m app.cli analyze PATH`** (backend): saves a run to the same SQLite database without the web UI.

## Honesty rules, and how they are enforced
- Every chart builder takes saved rows and returns `None` when data is unmeasured; tests compare plotted values with the
  database (severity counts, language lines, rank buckets, top functions, graph edges).
- No per-file health score is shown, because none exists in the engine. File-level view shows measured metrics and
  findings; MI is plotted only for files that have one.
- The score-history chart needs two recorded runs and is captioned that runs may differ in analyzer version, settings
  and commit. Nothing is interpolated or projected.
- Unmeasured values show "not measured"/"excluded", never 0 (also in JSON as `null`).
- Duplicate findings are labelled textual similarity only.

## Security notes
Analysed repositories are untrusted. HTML report escapes all values (a file named `<img src=x onerror=...>.py` is tested)
and has a CSP with no scripts. CSV cells starting with `= + - @` are prefixed with `'`. The database is opened read-only.

## Verification
| Check | Result |
|---|---|
| analyzer pytest (+5 import graph tests) | 82 passed |
| backend pytest (+ graph persistence, CLI) | 34 passed |
| dashboard pytest | 57 passed: store 9, graph metrics 5, exports 13, charts 13, comparison 9, Streamlit app 8 |
| frontend tsc / vitest / build | clean / 38 passed / OK (untouched) |
| Ruff (E,F,B,S,I) on new and changed Python | clean |
| Real Streamlit server + Chromium | all tabs rendered, no page errors; no horizontal overflow at 390 px; HTML, JSON and CSV downloaded through the browser and parsed (47 findings in JSON and CSV, 46 import edges) |
Test data is produced by the real analyzer over the sample repositories (`analyzer/tests/samples`), including a second run
after edits (file removed, file added) for comparison, and a hostile-name repository. Screenshots: `docs/screenshots/phase4/`.
The shown demo database was built from copies of the samples and of the analyzer's own source (clearly real analyses of those folders).

## Limitations
- Streamlit is a viewer: it cannot start analyses (use the web UI/API or the CLI). Read-only SQLite on a WAL database needs the file's directory to be readable.
- Dependency graph: Python only, internal imports only, layered layout (reading aid, not a measurement), capped at the 120 most connected files with a note. Imports of the repo's own package that do not resolve (for example analysing a folder *inside* a package) appear under external modules.
- Comparison matches findings by rule, file and subject and ignores line moves; renamed files look like one new plus one resolved finding. Scores from different analyzer versions or settings are flagged but still shown.
- HTML report has tables and CSS bars, not interactive charts (no scripts by design). It caps the full findings table at 200 rows (JSON/CSV have all).
- Dark theme only; no light-mode toggle. No authentication (localhost use).
- The React UI's Dependencies page is still "Not available from this backend yet"; exposing the stored graph through the API is a small follow-up, not done here.
- Complexity/MI/imports remain Python-only (Phase 3 limits unchanged).

## Handoff
Run: see `dashboard/README.md`. Key modules: `store.py` (read-only access), `compare.py`, `report.py`, `charts.py`, `depgraph.py`, `limits.py`, `ui.py`.
Schema change: new `import_graphs` table, created automatically by the backend's `create_all`; no migration tooling exists.

> Note (Phase 5): test counts grew after this report. The counts for the final release are in
> [final-report.md](final-report.md).
