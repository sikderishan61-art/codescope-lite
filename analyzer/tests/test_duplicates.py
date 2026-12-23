from __future__ import annotations

from codescope_analyzer.analyzers.duplicates import detect_duplicates
from codescope_analyzer.config import AnalysisConfig

BLOCK = """def calc_{n}(items, rate):
    total = 0
    for item in items:
        if item.price > 0:
            total += item.price * rate
        else:
            total -= 1
    result = round(total, 2)
    return result
"""


def _cfg(**kw) -> AnalysisConfig:  # noqa: ANN003
    return AnalysisConfig(duplicate_min_lines=5, duplicate_min_tokens=30, run_ruff=False, run_eslint=False, **kw)


def _detect(files: dict[str, str], **kw):  # noqa: ANN003
    return detect_duplicates([(p, "python", t) for p, t in files.items()], _cfg(**kw))


def test_sample_repository_exact_and_renamed_groups(messy_result) -> None:
    groups = {f.rule: f for f in messy_result.findings if f.rule.startswith("CS-DUP")}
    exact = groups["CS-DUP001"]
    assert exact.path == "dup_a.py" and (exact.line, exact.end_line) == (4, 12)
    assert [(loc["path"], loc["start_line"], loc["end_line"]) for loc in exact.data["locations"]] == [
        ("dup_a.py", 4, 12), ("dup_b.py", 6, 14)]
    renamed = groups["CS-DUP002"]
    assert {loc["path"] for loc in renamed.data["locations"]} == {"dup_a.py", "dup_b.py", "dup_c.py"}
    assert messy_result.duplicate_groups == 2


def test_textual_similarity_is_never_presented_as_semantic_equivalence(messy_result) -> None:
    for f in (f for f in messy_result.findings if f.rule.startswith("CS-DUP")):
        assert f.data["semantic_equivalence"] == "not_assessed"
        assert "Textual similarity only" in f.message
        assert "equivalent" not in f.message.replace("Semantic equivalence was not assessed", "")
    renamed = next(f for f in messy_result.findings if f.rule == "CS-DUP002")
    assert renamed.data["match_kind"] == "normalized_tokens" and "may behave differently" in renamed.message


def test_minimum_size_is_configurable() -> None:
    files = {"a.py": BLOCK.format(n="a"), "b.py": "X = 1\n\n" + BLOCK.format(n="a")}
    assert len(_detect(files).groups) == 1
    assert _detect(files).groups[0].unit_count == 9
    big = detect_duplicates([(p, "python", t) for p, t in files.items()],
                            AnalysisConfig(duplicate_min_lines=12, duplicate_min_tokens=30, run_ruff=False, run_eslint=False))
    assert big.groups == []
    tokens_high = detect_duplicates([(p, "python", t) for p, t in files.items()],
                                    AnalysisConfig(duplicate_min_lines=5, duplicate_min_tokens=500, run_ruff=False, run_eslint=False))
    assert tokens_high.groups == []


def test_whitespace_comments_and_blank_lines_are_ignored() -> None:
    noisy = BLOCK.format(n="a").replace("    total = 0\n", "    total = 0   # start here\n\n\n").replace("if item", "if   item")
    result = _detect({"a.py": BLOCK.format(n="a"), "b.py": noisy})
    assert [g.rule for g in result.groups] == ["CS-DUP001"]


def test_renamed_only_is_reported_as_structural_not_exact() -> None:
    other = BLOCK.format(n="z").replace("total", "acc").replace("rate", "factor").replace("2)", "3)")
    result = _detect({"a.py": BLOCK.format(n="a"), "b.py": other})
    assert [g.rule for g in result.groups] == ["CS-DUP002"]


def test_different_logic_is_not_a_duplicate() -> None:
    other = BLOCK.format(n="a").replace("if item.price > 0", "while item.price > 0")
    result = _detect({"a.py": BLOCK.format(n="a"), "b.py": other}, )
    assert not any(g.rule == "CS-DUP001" for g in result.groups)


def test_repeated_lines_inside_one_file_never_overlap_each_other() -> None:
    result = _detect({"a.py": "x = foo(1)\n" * 40})
    for group in result.groups:
        spans = sorted((o.start_line, o.end_line) for o in group.occurrences)
        assert all(prev_end < start for (_, prev_end), (start, _) in zip(spans, spans[1:], strict=False))
        assert all(end - start + 1 >= 5 for start, end in spans)


def test_import_blocks_are_not_duplicates() -> None:
    imports = "".join(f"import module_{i}\n" for i in range(12))
    assert _detect({"a.py": imports, "b.py": imports}).groups == []


def test_duplicated_line_counts_per_file() -> None:
    files = {"a.py": BLOCK.format(n="a"), "b.py": "X = 1\n" + BLOCK.format(n="a")}
    result = _detect(files)
    assert result.duplicated_units == {"a.py": 9, "b.py": 9}
    assert result.code_units == {"a.py": 9, "b.py": 10}


def test_javascript_tokenizer_handles_comments_strings_and_regex() -> None:
    js = ("function a(x) {\n  // note\n  const re = /ab+c/g;\n  if (x === \"//not a comment\") {\n"
          "    return re.test(`t ${x}`);\n  }\n  const y = x * 2 + 1;\n  return y;\n}\n")
    result = detect_duplicates([("a.js", "javascript", js), ("b.js", "javascript", js)], _cfg())
    assert [g.rule for g in result.groups] == ["CS-DUP001"]
    assert result.groups[0].occurrences[0].start_line == 1
