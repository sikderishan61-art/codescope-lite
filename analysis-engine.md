# CodeScope analysis engine (Phase 3)

Package `analyzer/src/codescope_analyzer`. Static and read-only: it parses text, it never imports,
runs, builds or installs anything from the analyzed repository.

## Analyzers

| Analyzer | Languages | Method | Rules |
|---|---|---|---|
| Complexity | Python | Radon (cyclomatic, MI, raw) + stdlib AST (cognitive, nesting, params, length) | CS-CX001 cyclomatic, CS-CX002 cognitive, CS-CX003 long function, CS-MI001 low MI |
| Unused imports | Python | AST, scope-aware | CS-IMP001 unused, CS-IMP002 wildcard |
| Duplicates | Python, JS/TS | token windows | CS-DUP001 exact text, CS-DUP002 normalized |
| Quality | Python (Ruff), JS (ESLint) | external tools, JSON output | `ruff:<code>`, `eslint:<rule>` |
| Import graph | Python | AST; edges only where an import resolves to a repository file | (data, no findings) |
| Parse errors | Python | AST | CS-PARSE001 |

Every finding has file, line (where available), rule id, description, severity, category and a suggestion.

### Severity
Complexity rules: value > T warning, > 2T serious, > 3T critical (defaults: cyclomatic 10, cognitive 15,
function length 80 lines). Ruff: `S`/`B` bugbear-security codes serious, `F` serious or warning, `E`/`W` warning
(see `rules.py`). Duplicates: warning (info for tiny blocks). Unused imports: warning; in `__init__.py` info
("probable re-export") and excluded from the score.

### Duplicates: textual, not semantic
Python uses `tokenize`; JS/TS a regex tokenizer (approximate). Import lines are ignored. Windows of
`duplicate_min_lines` (default 6) with at least `duplicate_min_tokens` (default 40) tokens are matched.
CS-DUP001 = identical after removing whitespace/comments. CS-DUP002 = identical after also normalizing
identifiers, numbers and strings. **Neither claims the code behaves the same**: findings carry
`semantic_equivalence: "not_assessed"` and say "Textual similarity only".

### Unused imports
`import a.b` binds `a`; aliases bind the alias; `__future__` skipped; `import x as x` and `__all__` entries
count as uses; string annotations are parsed. Dynamic use (`getattr`, `globals()`) is invisible: a limitation.

### Quality tools and missing tools
Ruff: `--isolated --no-cache`, select E,F,W,B,S, ignoring E501 and F401 (owned by our detector).
ESLint: `--no-config-lookup` with our own temporary config, so repository config (which is JavaScript) never loads.
TypeScript needs `@typescript-eslint/parser`; without it TS files are reported as **partial coverage**.
Tool status values: `ok`, `partial`, `missing`, `failed`, `disabled`, `not_applicable`. Anything other than
`ok`/`not_applicable` marks the run degraded and is shown in the UI. A missing tool is never success.

## Code Health score (0-100)

Grades: A >= 90, B >= 80, C >= 70, D >= 60, else F.

| Category | Weight | Formula |
|---|---|---|
| Complexity | 0.30 | per function min(cyclomatic band, cognitive band); band = 100 if v <= T, 60 if <= 2T, 30 if <= 3T, else 0; mean weighted by function lines |
| Maintainability | 0.20 | Radon MI mapped piecewise-linearly (>=50 -> 100, 20 -> 70, 10 -> 40, 0 -> 0), weighted by SLOC |
| Duplication | 0.20 | 100 - 5 x duplicated % of lines |
| Code quality | 0.20 | 100 - 2 x severity-weighted findings per KLOC (critical 10, serious 5, warning 2, info 0.5) |
| Unused imports | 0.10 | 100 - 10 x unused per KLOC |

A category that could not be measured (for example complexity in a JS-only repo) is excluded and its weight is
redistributed; the response reports `effectiveWeight`, `measured`, `formula` and `inputs` per category and
"Based on N of M categories". The score is a heuristic aid, not a verdict.

Code quality and unused imports are densities per thousand lines, so very small repositories score harshly: the
66-line `samples/demo-shop` has 9 findings and scores 51.0 (F), with duplication and unused imports at 0.

## Safety model
- Discovery never follows symlinks (`O_NOFOLLOW`), skips binary/oversize files, caps file count, records each skip.
- Git metadata is read as plain files; the `git` binary is never run (so `.git/config` hooks cannot fire).
- Archives: zip-slip rejected, links skipped, size measured while streaming, entry cap, no exec bits.
- External tools: no shell, scrubbed environment, temp `HOME`, timeouts, output cap, isolated config.
- Backend local paths must lie inside `CODESCOPE_LOCAL_ROOTS`.
Tests plant `setup.py`, `conftest.py`, `sitecustomize.py`, `eslint.config.js` and a hostile `.git/config` that
write marker files if executed, and assert the markers never appear.

## Run
`python -m codescope_analyzer analyze PATH [--json]`. Config: `AnalysisConfig` (thresholds, duplicate size,
file caps, tools on/off).

## Import graph (0.4.0)
Stored per run (`import_graphs` table). Edges link importing file to imported repository file; stdlib/third-party
imports are counted per top-level name, unresolved relative imports are counted. Module names come from
`__init__.py` package layout (namespace packages and ambiguous names are not resolved), the graph includes
imports inside functions and `TYPE_CHECKING` blocks, and is Python only. A run without a row has *not collected*
the graph; that is different from a graph with no edges.
