"""Compare two saved analyses of the same repository.

Only recorded values are compared. Findings are matched by a fingerprint that ignores line
numbers (so code that merely moved is not reported as new) and complexity values (a function
whose complexity changed is reported under "changed functions", not as a new and a resolved finding).
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from codescope_dashboard.store import RunBundle

SEVERITIES = ("critical", "serious", "warning", "info")


class ComparisonError(ValueError):
    pass


@dataclass(slots=True)
class Comparison:
    baseline: dict[str, Any]
    current: dict[str, Any]
    caveats: list[str]
    score_before: float | None
    score_after: float | None
    categories: pd.DataFrame  # id, label, before, after, delta (None where not measured)
    totals: pd.DataFrame  # metric, before, after, delta
    severity: pd.DataFrame  # severity, before, after, delta
    new_findings: pd.DataFrame
    resolved_findings: pd.DataFrame
    unchanged_count: int
    changed_functions: pd.DataFrame
    files_added: list[str] = field(default_factory=list)
    files_removed: list[str] = field(default_factory=list)

    @property
    def score_delta(self) -> float | None:
        if self.score_before is None or self.score_after is None:
            return None
        return round(self.score_after - self.score_before, 1)


def fingerprint(row: pd.Series) -> tuple[str, str, str]:
    data = row["data"] if isinstance(row["data"], dict) else {}
    key = data.get("function") or data.get("bound_name") or data.get("import")
    if not key:
        key = re.sub(r"\d+", "#", str(row["message"]))
    return (str(row["rule"]), str(row["path"]), str(key))


def _diff_findings(a: pd.DataFrame, b: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    def keyed(df: pd.DataFrame) -> dict[tuple[str, str, str], list[int]]:
        out: dict[tuple[str, str, str], list[int]] = defaultdict(list)
        for pos, (_, row) in enumerate(df.iterrows()):
            out[fingerprint(row)].append(pos)
        return out

    ka, kb = keyed(a), keyed(b)
    new_pos: list[int] = []
    gone_pos: list[int] = []
    same = 0
    for key in set(ka) | set(kb):
        ca, cb = len(ka.get(key, [])), len(kb.get(key, []))
        same += min(ca, cb)
        if cb > ca:
            new_pos.extend(kb[key][ca:])
        elif ca > cb:
            gone_pos.extend(ka[key][cb:])
    cols = ["severity", "rule", "path", "line", "title", "message"]
    return (
        b.iloc[sorted(new_pos)][cols].reset_index(drop=True),
        a.iloc[sorted(gone_pos)][cols].reset_index(drop=True),
        same,
    )


def _num(value: Any) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    return float(value)


def compare_runs(baseline: RunBundle, current: RunBundle) -> Comparison:
    if baseline.repository["id"] != current.repository["id"]:
        raise ComparisonError("Only two analyses of the same repository can be compared.")
    if baseline.run_id == current.run_id:
        raise ComparisonError("Choose two different analyses.")
    for bundle in (baseline, current):
        if bundle.run["status"] != "succeeded":
            raise ComparisonError("Only successful analyses can be compared.")

    caveats: list[str] = []
    ra, rb = baseline.run, current.run
    if ra.get("engine_version") != rb.get("engine_version"):
        caveats.append(
            f"Different analyzer versions ({ra.get('engine_version') or 'unknown'} vs "
            f"{rb.get('engine_version') or 'unknown'}): rules and scoring may differ, so differences are not "
            "necessarily changes in the code."
        )
    if ra.get("config") != rb.get("config"):
        caveats.append("The analysis settings (thresholds or exclusions) differ between the two runs.")
    if ra.get("commit_sha") and rb.get("commit_sha") and ra["commit_sha"] == rb["commit_sha"]:
        caveats.append("Both runs are of the same commit.")
    if not ra.get("commit_sha") or not rb.get("commit_sha"):
        caveats.append("A commit id was not recorded for at least one run, so the code revisions are unknown.")
    for label, bundle in (("Baseline", baseline), ("Current", current)):
        if bundle.run["degraded"]:
            caveats.append(f"{label} analysis was degraded (a tool or score category was not measured).")

    # categories (only measured ones carry a number)
    cat_a = {c["id"]: c for c in baseline.categories}
    cat_b = {c["id"]: c for c in current.categories}
    rows = []
    for cid in list(cat_b) + [c for c in cat_a if c not in cat_b]:
        ca, cb = cat_a.get(cid), cat_b.get(cid)
        before = _num(ca["score"]) if ca and ca.get("measured") else None
        after = _num(cb["score"]) if cb and cb.get("measured") else None
        rows.append({
            "id": cid, "label": (cb or ca)["label"], "before": before, "after": after,
            "delta": None if before is None or after is None else round(after - before, 1),
        })
    categories = pd.DataFrame(rows, columns=["id", "label", "before", "after", "delta"])

    def total(bundle: RunBundle, key: str) -> float | None:
        return _num(bundle.run.get(key))

    totals_rows = []
    for label, key in (("Files analysed", "files_analyzed"), ("Source lines", "loc"),
                       ("Findings", "issues_found"), ("Duplicate groups", "duplicate_groups")):
        before, after = total(baseline, key), total(current, key)
        totals_rows.append({"metric": label, "before": before, "after": after,
                            "delta": None if before is None or after is None else after - before})
    totals = pd.DataFrame(totals_rows)

    sev_a = Counter(baseline.findings["severity"])
    sev_b = Counter(current.findings["severity"])
    severity = pd.DataFrame(
        [{"severity": s, "before": sev_a.get(s, 0), "after": sev_b.get(s, 0),
          "delta": sev_b.get(s, 0) - sev_a.get(s, 0)} for s in SEVERITIES]
    )

    new_f, gone_f, same = _diff_findings(baseline.findings, current.findings)

    fa = baseline.functions[["path", "qualname", "cyclomatic", "cognitive"]]
    fb = current.functions[["path", "qualname", "cyclomatic", "cognitive"]]
    merged = fa.merge(fb, on=["path", "qualname"], suffixes=("_before", "_after"))
    merged["cyclomatic_delta"] = merged["cyclomatic_after"] - merged["cyclomatic_before"]
    merged["cognitive_delta"] = merged["cognitive_after"] - merged["cognitive_before"]
    changed = merged[(merged["cyclomatic_delta"] != 0) | (merged["cognitive_delta"] != 0)].copy()
    changed["_mag"] = changed["cyclomatic_delta"].abs() + changed["cognitive_delta"].abs()
    changed = changed.sort_values("_mag", ascending=False).drop(columns="_mag").reset_index(drop=True)

    pa, pb = set(baseline.files["path"]), set(current.files["path"])
    return Comparison(
        baseline=ra, current=rb, caveats=caveats,
        score_before=_num(ra.get("health_score")), score_after=_num(rb.get("health_score")),
        categories=categories, totals=totals, severity=severity,
        new_findings=new_f, resolved_findings=gone_f, unchanged_count=same,
        changed_functions=changed, files_added=sorted(pb - pa), files_removed=sorted(pa - pb),
    )
