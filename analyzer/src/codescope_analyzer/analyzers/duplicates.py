"""Duplicate-code detector over normalised token streams.

IMPORTANT - what "duplicate" means here
---------------------------------------
This is a *textual* detector. It compares token sequences after removing whitespace and comments:

* `CS-DUP001`: the blocks are identical token-for-token (exact textual duplicates).
* `CS-DUP002`: the blocks are identical only after identifiers, numbers and strings are replaced by
  placeholders (renamed/"type-2" clones). Same *shape*, possibly different behaviour.

Neither rule proves that two blocks behave the same. Semantic equivalence (same behaviour for all
inputs) is undecidable in general and is **not assessed**; every finding records
`semantic_equivalence: "not_assessed"`.

Algorithm: each file becomes a list of "line units" (physical lines that contain tokens, import
lines excluded). Every window of `min_lines` consecutive units is a key; windows that occur at two
or more non-overlapping places are merged into maximal blocks whose occurrence set is unchanged,
and blocks fully contained in a larger reported block are dropped.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from codescope_analyzer.analyzers.tokenizers import (
    NAME,
    NUMBER,
    STRING,
    Tok,
    tokenize_js,
    tokenize_python,
)
from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.models import Category, Finding, Severity
from codescope_analyzer.rules import CS_DUP_EXACT, CS_DUP_RENAMED, RULES

TOOL = "codescope/duplicates"
_PUNCT_ONLY_CLOSERS = frozenset(")]}{;,")


@dataclass(frozen=True, slots=True)
class LineUnit:
    start: int
    end: int
    exact: tuple[str, ...]
    renamed: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Occurrence:
    path: str
    start_line: int
    end_line: int
    units: int  # number of line units covered


@dataclass(frozen=True, slots=True)
class DuplicateGroup:
    rule: str
    occurrences: tuple[Occurrence, ...]
    unit_count: int
    token_count: int


@dataclass(slots=True)
class DuplicatesResult:
    groups: list[DuplicateGroup]
    findings: list[Finding]
    duplicated_units: dict[str, int]
    code_units: dict[str, int]
    skipped: dict[str, str]


def _is_import_line(first: Tok, rest: list[Tok], language: str) -> bool:
    if language == "python":
        return first.text == "import" or (first.text == "from" and any(t.text == "import" for t in rest))
    return first.text == "import" or (first.text == "export" and any(t.text == "from" for t in rest))


def _normalise(tok: Tok) -> str:
    if tok.kind == NAME:
        return "ID"
    if tok.kind == NUMBER:
        return "NUM"
    if tok.kind == STRING:
        return "STR"
    return tok.text


def build_units(tokens: list[Tok], language: str) -> tuple[list[LineUnit], int]:
    """Group tokens by starting line; returns (units without imports, total code units)."""
    by_line: dict[int, list[Tok]] = defaultdict(list)
    for tok in tokens:
        by_line[tok.line].append(tok)
    units: list[LineUnit] = []
    for line in sorted(by_line):
        toks = by_line[line]
        # a unit that is only closing punctuation is kept (it anchors block shape) but counts few tokens
        if _is_import_line(toks[0], toks[1:], language):
            continue
        units.append(
            LineUnit(
                start=line,
                end=max(t.end_line for t in toks),
                exact=tuple(t.text for t in toks),
                renamed=tuple(_normalise(t) for t in toks),
            )
        )
    return units, len(by_line)


def _find_groups(
    files: list[tuple[str, list[LineUnit]]], mode: str, config: AnalysisConfig
) -> list[tuple[tuple[tuple[int, int], ...], int, int]]:
    """Return blocks as (occurrences[(file_idx, first_unit_idx)], unit_count, token_count)."""
    window = config.duplicate_min_lines
    interned: dict[tuple[str, ...], int] = {}
    ids: list[list[int]] = []
    for _, units in files:
        row: list[int] = []
        for unit in units:
            key = unit.exact if mode == "exact" else unit.renamed
            row.append(interned.setdefault(key, len(interned)))
        ids.append(row)

    windows: dict[tuple[int, ...], list[tuple[int, int]]] = defaultdict(list)
    for file_idx, row in enumerate(ids):
        for i in range(len(row) - window + 1):
            windows[tuple(row[i : i + window])].append((file_idx, i))

    sig_to_key: dict[tuple[tuple[int, int], ...], tuple[int, ...]] = {}
    for key, occs in windows.items():
        if len(occs) < 2:
            continue
        kept: list[tuple[int, int]] = []
        last: dict[int, int] = {}
        for file_idx, start in sorted(occs):
            if file_idx in last and start < last[file_idx] + window:
                continue  # overlaps an earlier occurrence in the same file
            kept.append((file_idx, start))
            last[file_idx] = start
        if len(kept) >= 2:
            sig_to_key[tuple(kept)] = key

    def shifted(sig: tuple[tuple[int, int], ...], by: int) -> tuple[tuple[int, int], ...]:
        return tuple((f, s + by) for f, s in sig)

    blocks: list[tuple[tuple[tuple[int, int], ...], int, int]] = []
    for sig in sig_to_key:
        if shifted(sig, -1) in sig_to_key:
            continue  # not the start of a chain
        steps = 0
        current = sig
        while shifted(current, 1) in sig_to_key:
            current = shifted(current, 1)
            steps += 1
        unit_count = window + steps
        first_file, first_start = sig[0]
        tokens = sum(
            len(files[first_file][1][i].exact) for i in range(first_start, first_start + unit_count)
        )
        if tokens >= config.duplicate_min_tokens:
            blocks.append((sig, unit_count, tokens))
    return blocks


def _volume_severity(unit_count: int, copies: int, renamed: bool) -> Severity:
    volume = unit_count * (copies - 1)
    severity = Severity.WARNING if volume >= 30 else Severity.INFO
    if renamed:
        severity = Severity.INFO
    return severity


def detect_duplicates(
    sources: list[tuple[str, str, str]], config: AnalysisConfig
) -> DuplicatesResult:
    """`sources` is a list of (relative path, language, text)."""
    prepared: list[tuple[str, list[LineUnit]]] = []
    code_units: dict[str, int] = {}
    skipped: dict[str, str] = {}
    for path, language, text in sources:
        tokens = tokenize_python(text) if language == "python" else tokenize_js(text)
        if tokens is None:
            skipped[path] = "could not be tokenised"
            continue
        units, total_units = build_units(tokens, language)
        code_units[path] = total_units
        prepared.append((path, units))

    groups: list[DuplicateGroup] = []
    claimed: dict[str, list[tuple[int, int]]] = defaultdict(list)
    exact_blocks = [(b, "exact") for b in _find_groups(prepared, "exact", config)]
    renamed_blocks = [(b, "renamed") for b in _find_groups(prepared, "renamed", config)]
    all_blocks = sorted(
        exact_blocks + renamed_blocks,
        key=lambda item: (item[1] != "exact", -item[0][1], item[0][0]),
    )
    for (sig, unit_count, tokens), mode in all_blocks:
        occurrences: list[Occurrence] = []
        for file_idx, start in sig:
            path, units = prepared[file_idx]
            first, last = units[start], units[start + unit_count - 1]
            occurrences.append(Occurrence(path, first.start, last.end, unit_count))
        if all(
            any(a <= o.start_line and o.end_line <= b for a, b in claimed[o.path]) for o in occurrences
        ):
            continue
        if mode == "renamed":
            texts = {
                tuple(prepared[f][1][i].exact for i in range(s, s + unit_count)) for f, s in sig
            }
            if len(texts) == 1:
                continue  # already reported as exact
        for occ in occurrences:
            claimed[occ.path].append((occ.start_line, occ.end_line))
        groups.append(
            DuplicateGroup(
                CS_DUP_EXACT if mode == "exact" else CS_DUP_RENAMED,
                tuple(sorted(occurrences, key=lambda o: (o.path, o.start_line))),
                unit_count,
                tokens,
            )
        )

    groups.sort(key=lambda g: (-g.unit_count * len(g.occurrences), g.occurrences[0].path, g.occurrences[0].start_line))

    # duplicated line units per file (union of ranges, counted once per file)
    unit_sets: dict[str, set[int]] = defaultdict(set)
    path_units = {path: units for path, units in prepared}
    for group in groups:
        for occ in group.occurrences:
            for unit in path_units[occ.path]:
                if occ.start_line <= unit.start and unit.end <= occ.end_line:
                    unit_sets[occ.path].add(unit.start)
    duplicated = {path: len(lines) for path, lines in unit_sets.items()}

    findings = [_finding(group) for group in groups]
    return DuplicatesResult(groups, findings, duplicated, code_units, skipped)


def _finding(group: DuplicateGroup) -> Finding:
    renamed = group.rule == CS_DUP_RENAMED
    first = group.occurrences[0]
    others = group.occurrences[1:]
    where = ", ".join(f"{o.path}:{o.start_line}-{o.end_line}" for o in others[:5])
    if len(others) > 5:
        where += f" and {len(others) - 5} more"
    lines = first.end_line - first.start_line + 1
    if renamed:
        caveat = (
            "Textual similarity only: identifiers, numbers and strings were ignored when "
            "comparing, so the copies may behave differently. Semantic equivalence was not assessed."
        )
        lead = "Structurally similar block"
    else:
        caveat = (
            "Textual similarity only: the tokens are identical, but whether the copies are "
            "meant to change together is not assessed."
        )
        lead = "Duplicated block"
    message = (
        f"{lead} of {lines} lines ({group.unit_count} code lines) also appears in {where}. {caveat}"
    )
    return Finding(
        rule=group.rule,
        severity=_volume_severity(group.unit_count, len(group.occurrences), renamed),
        category=Category.DUPLICATION,
        tool=TOOL,
        path=first.path,
        line=first.start_line,
        end_line=first.end_line,
        title=RULES[group.rule].title,
        message=message,
        suggestion=RULES[group.rule].suggestion,
        data={
            "match_kind": "normalized_tokens" if renamed else "exact_text",
            "semantic_equivalence": "not_assessed",
            "code_lines": group.unit_count,
            "tokens": group.token_count,
            "locations": [
                {"path": o.path, "start_line": o.start_line, "end_line": o.end_line}
                for o in group.occurrences
            ],
        },
    )
