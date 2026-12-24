from __future__ import annotations

import csv
import io
import json
import re
from datetime import UTC, datetime

from codescope_dashboard import report
from codescope_dashboard.report import SCHEMA, findings_csv, to_json

FIXED = datetime(2027, 1, 2, 3, 4, 5, tzinfo=UTC)


def test_json_export_is_valid_and_matches_the_database(messy1):
    doc = json.loads(to_json(messy1, FIXED))
    assert doc["schema"] == SCHEMA
    assert doc["exported_at"] == "2027-01-02T03:04:05Z"
    assert doc["analysis"]["id"] == messy1.run_id
    assert doc["analysis"]["started_at"].endswith("Z") and "T" in doc["analysis"]["started_at"]
    assert doc["health"]["score"] == messy1.run["health_score"]
    assert len(doc["findings"]) == len(messy1.findings) == 14
    assert len(doc["files"]) == 7 and len(doc["functions"]) == len(messy1.functions)
    assert doc["summary"]["findings_by_severity"] == {"critical": 0, "serious": 3, "warning": 9, "info": 2}
    assert doc["import_graph_status"] == "collected"
    assert doc["limitations"]["general"] and isinstance(doc["limitations"]["this_analysis"], list)
    assert {c["id"] for c in doc["health"]["categories"]} == {c["id"] for c in messy1.categories}


def test_json_keeps_unmeasured_values_as_null_not_zero(js_bundle):
    doc = json.loads(to_json(js_bundle))
    assert all(f["maintainability_index"] is None for f in doc["files"])
    assert all(f["cyclomatic_max"] is None for f in doc["files"])
    assert doc["functions"] == []
    assert any(not c["measured"] and c["score"] is None for c in doc["health"]["categories"])


def test_json_graph_export(graph_bundle):
    doc = json.loads(to_json(graph_bundle))
    assert len(doc["import_graph"]["edges"]) == 8


def test_csv_has_one_row_per_finding_and_expected_columns(messy1):
    rows = list(csv.DictReader(io.StringIO(findings_csv(messy1.findings))))
    assert len(rows) == 14
    assert list(rows[0]) == list(report.CSV_COLUMNS)
    imp = [r for r in rows if r["rule"] == "CS-IMP001"]
    assert sorted(int(r["line"]) for r in imp) == [2, 4, 5, 6, 7]
    assert all(r["path"] and r["rule"] and r["severity"] and r["message"] for r in rows)


def test_csv_neutralises_spreadsheet_formulas(hostile):
    text = findings_csv(hostile.findings)
    rows = list(csv.DictReader(io.StringIO(text)))
    evil = [r for r in rows if "HYPERLINK" in r["path"]]
    assert evil and all(r["path"].startswith("'=") for r in evil)
    assert not any(cell[:1] in "=+-@" for r in rows for cell in r.values() if cell)


def test_csv_of_empty_selection_is_header_only(messy1):
    assert findings_csv(messy1.findings.iloc[0:0]).strip() == ",".join(report.CSV_COLUMNS)


def test_html_report_content(messy1):
    html = report.build_html(messy1, FIXED)
    assert "local/messy_project" in html
    assert report.fmt_ts(messy1.run["started_at"]) in html  # analysis timestamp
    assert "2027-01-02 03:04:05 UTC" in html  # export timestamp, separate
    for heading in ("Repository and analysis metadata", "Code Health score", "Findings by severity", "Most complex functions",
                    "Duplicate code", "Unused imports", "Code quality recommendations", "Analyzer limitations", "Tool status"):
        assert heading in html
    assert "branchy" in html and "CS-IMP001" in html
    assert "Textual similarity only" in html
    assert "Static analysis only" in html  # general limitation
    assert messy1.run["engine_version"] in html


def test_html_report_is_self_contained_and_scriptless(messy1):
    html = report.build_html(messy1)
    assert "<script" not in html.lower()
    assert not re.search(r"(src|href)=\"https?://", html)
    assert "Content-Security-Policy" in html


def test_html_escapes_untrusted_paths(hostile):
    html = report.build_html(hostile)
    assert "<img src=x" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;.py" in html


def test_html_labels_missing_metrics(js_bundle):
    html = report.build_html(js_bundle)
    assert "No functions were measured" in html
    assert "not measured" in html
    assert "Incomplete analysis" in html or not js_bundle.run["degraded"]
    assert "Not measured: no Python files were analysed" in html


def test_html_says_when_the_graph_was_not_collected(messy1):
    from dataclasses import replace

    html = report.build_html(replace(messy1, graph=None))
    assert "Not collected for this analysis" in html


def test_html_caps_long_finding_tables_and_says_so(messy1):
    html = report.build_html(messy1, max_findings=3)
    assert "Showing the first 3 of 14" in html


def test_file_stem_is_filesystem_safe(hostile):
    stem = report.file_stem(hostile)
    assert re.fullmatch(r"codescope-[A-Za-z0-9_-]+-\d{8}-\d{4}", stem)
