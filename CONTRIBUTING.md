# Contributing to CodeScope Lite

Thanks for helping. This project analyses other people's code, so a few rules matter more than usual.

## Ground rules

1. **Never execute analysed code.** The analyzer parses text only. Do not `import`, `exec`, `eval`, run `setup.py`,
   `conftest.py`, build scripts or repository-provided tool configs, and do not call the `git` binary on analysed
   repositories (git hooks and `core.fsmonitor` run programs). Add a marker test if you touch discovery, archives or tools
   (see `analyzer/tests/test_safety.py`).
2. **No fake results.** Every number shown must come from a real analysis. Unmeasured values are `null` /
   "not measured", never `0`. Sample data is allowed only in clearly labelled fixtures.
3. **Missing tools are reported, not hidden.** If Ruff or ESLint is absent the run is marked degraded and says why.
4. **Treat repository content as hostile.** File names, paths and messages come from the analysed repository:
   escape them in HTML, neutralise them in CSV and Markdown, and never build shell commands from them.
5. **Keep dependencies small.** Justify any new runtime dependency in the pull request.

## Setup

```bash
git clone <your fork> && cd codescope-lite
python3 -m venv .venv && source .venv/bin/activate      # Python 3.11 or newer
pip install -r requirements-dev.txt
(cd frontend && npm ci)
```

## Running the tests

Each package has its own suite; run them from their folder (they use different `tests` packages):

```bash
(cd analyzer  && pytest)
(cd backend   && pytest)
(cd dashboard && pytest)
(cd frontend  && npm test && npm run typecheck && npm run build)
ruff check .                                   # configuration in ruff.toml
```

ESLint is optional; tests that need it are skipped when it is not on `PATH`.

## Test data

- `analyzer/tests/samples/` are small repositories **with known expected results** (exact lines and values are
  asserted). Change a sample only together with the tests that use it.
  **Never run `ruff --fix` or a formatter over them**; `ruff.toml` excludes them for that reason.
- `samples/demo-shop/` is the sample users try. After editing it run `python samples/build_demo_zip.py`;
  a test fails if the zip is stale.
- Dashboard and backend tests build real databases by running the real analyzer, not hand-written rows.

## Adding or changing a rule

1. Add the rule to `analyzer/src/codescope_analyzer/rules.py` (id, title, severity, advice).
2. Implement it in the matching module under `analyzers/`. Every finding needs a path, a line where available,
   the rule id, a description and a severity.
3. Add a sample with a known expected result and a test. Update `docs/analysis-engine.md`.
4. If the Code Health score is affected, document the formula change in `docs/analysis-engine.md`.

## Style

- Python: `ruff check .` must pass; type hints on public functions; docstrings explain *why*.
- TypeScript: `npm run typecheck` must pass; follow the existing feature folders.
- Commits: short imperative subject; describe behaviour changes in the body.

## Pull request checklist

- [ ] Tests added or updated, and all suites above pass locally
- [ ] No analysed code is executed by the change
- [ ] Missing data is labelled, not zero-filled
- [ ] Docs updated (`README.md`, `docs/`) when behaviour changes

## Reporting security problems

Please do not open a public issue for a vulnerability (for example an archive-extraction or code-execution path).
Contact the maintainers privately.
