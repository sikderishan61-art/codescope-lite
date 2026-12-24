from __future__ import annotations

from dataclasses import replace

import pytest

from codescope_dashboard import charts
from codescope_dashboard.compare import ComparisonError, compare_runs


def test_compare_two_saved_runs(messy1, messy2):
    result = compare_runs(messy1, messy2)
    assert result.score_before == messy1.run["health_score"]
    assert result.score_after == messy2.run["health_score"]
    assert result.score_delta == round(messy2.run["health_score"] - messy1.run["health_score"], 1)
    assert result.files_added == ["new_unused.py"]
    assert result.files_removed == ["dup_c.py"]
    new_rules = result.new_findings[["rule", "path"]].itertuples(index=False)
    assert ("CS-IMP001", "new_unused.py") in set(new_rules)
    assert len(result.new_findings) - len(result.resolved_findings) == len(messy2.findings) - len(messy1.findings)
    # every finding of the baseline is either unchanged or resolved
    assert result.unchanged_count + len(result.resolved_findings) == len(messy1.findings)
    assert result.unchanged_count + len(result.new_findings) == len(messy2.findings)


def test_compare_totals_and_severity_come_from_saved_rows(messy1, messy2):
    result = compare_runs(messy1, messy2)
    totals = result.totals.set_index("metric")
    assert totals.loc["Findings", "before"] == len(messy1.findings)
    assert totals.loc["Findings", "after"] == len(messy2.findings)
    assert totals.loc["Files analysed", "delta"] == 0
    sev = result.severity.set_index("severity")
    for s in charts.SEVERITIES:
        assert sev.loc[s, "before"] == (messy1.findings["severity"] == s).sum()
        assert sev.loc[s, "after"] == (messy2.findings["severity"] == s).sum()
        assert sev.loc[s, "delta"] == sev.loc[s, "after"] - sev.loc[s, "before"]


def test_compare_is_symmetric_in_new_and_resolved(messy1, messy2):
    forward, backward = compare_runs(messy1, messy2), compare_runs(messy2, messy1)
    assert len(forward.new_findings) == len(backward.resolved_findings)
    assert len(forward.resolved_findings) == len(backward.new_findings)
    assert forward.files_added == backward.files_removed


def test_moved_code_is_not_reported_as_new(messy1):
    shifted = messy1.findings.copy()
    shifted["line"] = shifted["line"].fillna(0) + 100
    result = compare_runs(messy1, replace(messy1, run={**messy1.run, "id": "run_other"}, findings=shifted))
    assert result.new_findings.empty and result.resolved_findings.empty
    assert result.unchanged_count == len(messy1.findings)


def test_changed_functions_are_reported(messy1):
    functions = messy1.functions.copy()
    idx = functions.index[functions["qualname"] == "branchy"][0]
    functions.loc[idx, "cyclomatic"] += 4
    other = replace(messy1, run={**messy1.run, "id": "run_other"}, functions=functions)
    changed = compare_runs(messy1, other).changed_functions
    assert list(changed["qualname"]) == ["branchy"]
    assert changed.iloc[0]["cyclomatic_delta"] == 4


def test_cannot_compare_different_repositories_or_the_same_run(messy1, graph_bundle):
    with pytest.raises(ComparisonError, match="same repository"):
        compare_runs(messy1, graph_bundle)
    with pytest.raises(ComparisonError, match="different"):
        compare_runs(messy1, messy1)


def test_failed_runs_cannot_be_compared(messy1, messy2):
    failed = replace(messy2, run={**messy2.run, "status": "failed"})
    with pytest.raises(ComparisonError, match="successful"):
        compare_runs(messy1, failed)


def test_caveats_are_surfaced(messy1, messy2):
    other = replace(messy2, run={**messy2.run, "engine_version": "0.1.0", "config": {"x": 1}, "commit_sha": None})
    text = " ".join(compare_runs(messy1, other).caveats)
    assert "Different analyzer versions" in text and "settings" in text and "commit id was not recorded" in text


def test_unmeasured_categories_have_no_delta(messy1, js_bundle):
    # js_bundle is a different repo, so build a same-repo pair where one side lacks a measured category
    cats = [dict(c, measured=False, score=None) if c["id"] == messy1.categories[0]["id"] else c for c in messy1.categories]
    other = replace(messy1, run={**messy1.run, "id": "run_other"}, categories=cats)
    row = compare_runs(messy1, other).categories.set_index("id").loc[messy1.categories[0]["id"]]
    assert row["after"] is None or row["after"] != row["after"]
    assert row["delta"] is None or row["delta"] != row["delta"]
