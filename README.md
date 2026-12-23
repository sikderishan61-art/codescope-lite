# CodeScope dashboard (Phase 4)

Streamlit + Plotly analytics over analyses saved in SQLite by the CodeScope backend. It is **read-only**
(the database is opened with `mode=ro`) and runs no analysis itself.

```bash
pip install -e ../analyzer -r ../backend/requirements.txt   # analyses are created by the backend
pip install -e .                                             # streamlit + plotly

# 1. create real analyses (either way writes to the same SQLite file)
cd ../backend && python -m app.cli analyze /absolute/path/to/repo      # or use the web UI / API
# 2. open the dashboard
cd ../dashboard && streamlit run app.py                                 # http://localhost:8501
```

The database is `CODESCOPE_DATABASE_URL` (default `backend/data/codescope.db`; relative `sqlite:///` paths are
relative to the folder you start Streamlit from, so use an absolute path when in doubt).

| Tab | Contents (all from saved rows) |
|---|---|
| Overview | metadata, files, lines, language split, severity breakdown, score categories with formulas |
| Complexity | cyclomatic and cognitive distributions, most complex functions, classes |
| Findings | filters, CSV of the filtered view, duplicate groups (textual similarity only), unused imports |
| Files | findings per file, maintainability index scatter, per-file metrics (no per-file score exists) |
| Dependencies | Python import graph, fan-in/out, cycles, external modules |
| History and compare | every saved run, recorded-score chart (2+ runs), compare two runs |
| Report and export | HTML report, JSON results, findings CSV, tool status, recommendations, limitations |

Missing data is labelled, never zero-filled: charts return nothing and the page says why
(for example complexity for JavaScript-only repositories, or the import graph for runs saved before analyzer 0.4.0).

Tests: `pytest` in this folder builds real databases with the real analyzer (needs `../backend` and `../analyzer`).
