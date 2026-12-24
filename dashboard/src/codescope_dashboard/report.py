"""Exports of one saved analysis: JSON, findings CSV and a self-contained HTML report.

Everything exported is read from the database. File paths, messages and names come from the analysed
repository and are untrusted: the HTML report escapes every value and carries no script, and the CSV
neutralises cells a spreadsheet would execute as formulas.
"""

from __future__ import annotations

import csv
import html
import io
import json
from datetime import UTC, datetime
from typing import Any

import pandas as pd

from codescope_dashboard import __version__
from codescope_dashboard.limits import GENERAL, run_limitations
from codescope_dashboard.store import RunBundle

SCHEMA = "codescope.analysis/1"
SEVERITY_ORDER = ("critical", "serious", "warning", "info")
CSV_COLUMNS = ("severity", "rule", "category", "tool", "path", "line", "end_line", "column", "title",
               "message", "suggestion")


def parse_ts(value: Any) -> datetime | None:
    """The backend stores UTC timestamps; SQLite hands them back without a zone."""
    if value is None or value == "":
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def iso_ts(value: Any) -> str | None:
    parsed = parse_ts(value)
    return parsed.isoformat().replace("+00:00", "Z") if parsed else None


def fmt_ts(value: Any) -> str:
    parsed = parse_ts(value)
    return parsed.strftime("%Y-%m-%d %H:%M:%S UTC") if parsed else "not recorded"


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    clean = df.astype(object).where(df.notna(), None)
    return clean.to_dict("records")


def _json_default(value: Any) -> Any:
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"not serialisable: {type(value).__name__}")


def severity_counts(findings: pd.DataFrame) -> dict[str, int]:
    counts = findings["severity"].value_counts().to_dict()
    return {s: int(counts.get(s, 0)) for s in SEVERITY_ORDER}


def build_export(bundle: RunBundle, exported_at: datetime | None = None) -> dict[str, Any]:
    run, repo = bundle.run, bundle.repository
    health = run.get("health") or {}
    graph = bundle.graph
    findings = _records(bundle.findings.drop(columns=["id", "run_id"], errors="ignore"))
    return {
        "schema": SCHEMA,
        "exported_at": (exported_at or datetime.now(UTC)).isoformat().replace("+00:00", "Z"),
        "exported_by": f"codescope-dashboard {__version__}",
        "repository": {
            "id": repo["id"], "name": repo["name"], "provider": repo["provider"], "url": repo["url"],
            "source_kind": repo["source_kind"], "default_branch": repo.get("default_branch"),
            "added_at": iso_ts(repo.get("added_at")),
        },
        "analysis": {
            "id": run["id"], "status": run["status"], "trigger": run.get("trigger"),
            "branch": run.get("branch"), "commit_sha": run.get("commit_sha"),
            "started_at": iso_ts(run.get("started_at")), "finished_at": iso_ts(run.get("finished_at")),
            "duration_ms": run.get("duration_ms"), "engine_version": run.get("engine_version"),
            "degraded": run["degraded"], "config": run.get("config", {}),
            "tool_statuses": run.get("tool_statuses", []), "warnings": run.get("warnings", []),
            "skipped_files": run.get("skipped", []),
        },
        "health": {
            "score": run.get("health_score"), "grade": run.get("health_grade"),
            "method": health.get("method"), "categories": bundle.categories,
        },
        "summary": {
            "files_analyzed": run.get("files_analyzed"), "source_lines": run.get("loc"),
            "findings": run.get("issues_found"), "duplicate_groups": run.get("duplicate_groups"),
            "languages_source_lines": run.get("languages", {}),
            "findings_by_severity": severity_counts(bundle.findings),
        },
        "files": _records(bundle.files.drop(columns=["id", "run_id"], errors="ignore")),
        "functions": _records(bundle.functions.drop(columns=["id", "run_id"], errors="ignore")),
        "classes": _records(bundle.classes.drop(columns=["id", "run_id"], errors="ignore")),
        "findings": findings,
        "improvements": run.get("improvements", []),
        "import_graph": graph,
        "import_graph_status": "collected" if graph is not None else "not_collected",
        "limitations": {"general": list(GENERAL), "this_analysis": run_limitations(run, bundle.categories, graph)},
    }


def to_json(bundle: RunBundle, exported_at: datetime | None = None) -> str:
    return json.dumps(build_export(bundle, exported_at), indent=2, default=_json_default, allow_nan=False,
                      ensure_ascii=False)


# ---------------------------------------------------------------------------- CSV
def _csv_safe(value: Any) -> Any:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value  # stops Excel/Sheets from evaluating the cell as a formula
    return value


def findings_csv(findings: pd.DataFrame) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for row in findings.to_dict("records"):
        out = []
        for col in CSV_COLUMNS:
            value = row.get(col)
            if col in ("line", "end_line", "column") and value is not None and not pd.isna(value):
                value = int(value)
            out.append(_csv_safe(value))
        writer.writerow(out)
    return buffer.getvalue()


# ---------------------------------------------------------------------------- HTML
_CSS = """
:root{color-scheme:light dark;--bg:#fff;--fg:#1a1d23;--mut:#5d6573;--line:#d9dde4;--card:#f6f7f9;--acc:#2f6fed;
--critical:#c62828;--serious:#e65100;--warning:#b28704;--info:#546e7a}
@media (prefers-color-scheme:dark){:root{--bg:#0f1115;--fg:#e6e8ec;--mut:#9aa3b2;--line:#2a2f3a;--card:#171a21;--acc:#6ea0ff;
--critical:#ff6b6b;--serious:#ff9a4d;--warning:#e6c34d;--info:#8ea4b0}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1040px;margin:0 auto;padding:32px 20px 64px}h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:36px 0 10px;
border-bottom:1px solid var(--line);padding-bottom:6px}p{margin:6px 0}.mut{color:var(--mut)}
table{border-collapse:collapse;width:100%;font-size:13.5px;margin:8px 0}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);
vertical-align:top}th{color:var(--mut);font-weight:600}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
code{font:12.5px ui-monospace,SFMono-Regular,Menlo,monospace;word-break:break-all}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:12px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px}.card b{display:block;font-size:22px}
.bar{background:var(--card);border-radius:4px;height:10px;min-width:80px}.bar i{display:block;height:10px;border-radius:4px;background:var(--acc)}
.tag{font-weight:600}.critical{color:var(--critical)}.serious{color:var(--serious)}.warning{color:var(--warning)}.info{color:var(--info)}
.note{background:var(--card);border-left:3px solid var(--serious);padding:8px 12px;margin:10px 0;border-radius:4px}
ul{padding-left:20px}li{margin:4px 0}@media print{body{background:#fff;color:#000}main{max-width:none}}
"""


def _e(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _num(value: Any, digits: int = 0) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return '<span class="mut">not measured</span>'
    return f"{value:,.{digits}f}"


def _table(headers: list[tuple[str, bool]], rows: list[list[str]], empty: str) -> str:
    if not rows:
        return f'<p class="mut">{_e(empty)}</p>'
    head = "".join(f'<th class="{"n" if num else ""}">{_e(h)}</th>' for h, num in headers)
    body = "".join(
        "<tr>" + "".join(f'<td class="{"n" if headers[i][1] else ""}">{cell}</td>' for i, cell in enumerate(r)) + "</tr>"
        for r in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def _loc(path: Any, line: Any) -> str:
    where = _e(path)
    if line is not None and not pd.isna(line):
        where += f":{int(line)}"
    return f"<code>{where}</code>"


def build_html(bundle: RunBundle, exported_at: datetime | None = None, max_findings: int = 200) -> str:
    run, repo = bundle.run, bundle.repository
    exported = (exported_at or datetime.now(UTC)).strftime("%Y-%m-%d %H:%M:%S UTC")
    findings, files, functions = bundle.findings, bundle.files, bundle.functions
    counts = severity_counts(findings)
    total_findings = int(len(findings))
    parts: list[str] = []
    add = parts.append

    score = run.get("health_score")
    score_txt = "not scored" if score is None else f"{score:.1f} / 100 (grade {_e(run.get('health_grade'))})"
    add(f"<h1>{_e(repo['name'])}: code analysis report</h1>")
    add(f'<p class="mut">Analysis <code>{_e(run["id"])}</code> run {_e(fmt_ts(run.get("started_at")))}. '
        f"Report exported {_e(exported)}.</p>")
    if run["degraded"]:
        add('<div class="note"><b>Incomplete analysis.</b> A tool or score category could not be measured. '
            "Missing values are marked <i>not measured</i> and the score only covers what was measured. See Limitations.</div>")

    add("<h2>Repository and analysis metadata</h2>")
    meta = [
        ("Repository", repo["name"]), ("Source", f"{repo['source_kind']} ({repo['provider']})"),
        ("Location", repo["url"]), ("Branch", run.get("branch") or repo.get("default_branch") or "not recorded"),
        ("Commit", run.get("commit_sha") or "not recorded"), ("Analysis started", fmt_ts(run.get("started_at"))),
        ("Analysis finished", fmt_ts(run.get("finished_at"))),
        ("Duration", f"{run['duration_ms'] / 1000:.1f} s" if run.get("duration_ms") is not None else "not recorded"),
        ("Analyzer version", run.get("engine_version") or "not recorded"), ("Trigger", run.get("trigger") or "not recorded"),
    ]
    add(_table([("Field", False), ("Value", False)], [[_e(k), _e(v)] for k, v in meta], ""))
    cfg = run.get("config") or {}
    if cfg:
        add(f'<p class="mut">Settings: <code>{_e(json.dumps(cfg, sort_keys=True))}</code></p>')

    add("<h2>Summary</h2>")
    cards = [("Code Health", score_txt if score is not None else "not scored"),
             ("Files analysed", _num(run.get("files_analyzed"))), ("Source lines", _num(run.get("loc"))),
             ("Findings", _num(run.get("issues_found"))), ("Duplicate groups", _num(run.get("duplicate_groups")))]
    add('<div class="cards">' + "".join(
        f'<div class="card"><span class="mut">{_e(k)}</span><b>{v if k != "Code Health" else _e(v)}</b></div>' for k, v in cards
    ) + "</div>")

    add("<h2>Code Health score</h2>")
    add(f'<p class="mut">{_e((run.get("health") or {}).get("method") or "")}</p>')
    cat_rows = []
    for c in bundle.categories:
        measured = bool(c.get("measured"))
        cat_rows.append([
            _e(c["label"]), _num(c["score"], 1) if measured else '<span class="mut">not measured</span>',
            f"{c['weight']:.2f}", f"{c['effective_weight']:.2f}" if measured else "excluded",
            f"<code>{_e(c.get('formula'))}</code><br><span class='mut'>{_e(c.get('summary'))}</span>",
        ])
    add(_table([("Category", False), ("Score", True), ("Weight", True), ("Effective", True), ("Formula and result", False)],
               cat_rows, "No category scores were saved."))

    add("<h2>Findings by severity</h2>")
    top = max(counts.values(), default=0) or 1
    add(_table([("Severity", False), ("Findings", True), ("", False)],
               [[f'<span class="tag {s}">{_e(s)}</span>', str(n),
                 f'<div class="bar"><i style="width:{round(100 * n / top)}%"></i></div>'] for s, n in counts.items()], ""))

    add("<h2>Languages</h2>")
    langs = sorted((run.get("languages") or {}).items(), key=lambda kv: -kv[1])
    add(_table([("Language", False), ("Source lines", True)], [[_e(k), _num(v)] for k, v in langs], "No language data saved."))

    add("<h2>Most complex functions</h2>")
    if functions.empty:
        add('<p class="mut">No functions were measured (complexity is measured for Python files only).</p>')
    else:
        top_fn = functions.sort_values(["cyclomatic", "cognitive"], ascending=False).head(15)
        add(_table([("Function", False), ("Location", False), ("Cyclomatic", True), ("Cognitive", True), ("Lines", True)],
                   [[_e(r.qualname), _loc(r.path, r.line), str(r.cyclomatic), str(r.cognitive), str(r.loc)]
                    for r in top_fn.itertuples()], ""))

    def rule_table(prefixes: tuple[str, ...], empty: str, cap: int = 50) -> None:
        sub = findings[findings["rule"].str.startswith(prefixes)]
        add(_table([("Severity", False), ("Rule", False), ("Location", False), ("Detail", False)],
                   [[f'<span class="tag {_e(r.severity)}">{_e(r.severity)}</span>', _e(r.rule), _loc(r.path, r.line), _e(r.message)]
                    for r in sub.head(cap).itertuples()], empty))
        if len(sub) > cap:
            add(f'<p class="mut">Showing {cap} of {len(sub)}. The JSON and CSV exports contain all of them.</p>')

    add("<h2>Duplicate code</h2>")
    add('<p class="mut">Textual similarity only. Matching code is not proven to be semantically equivalent.</p>')
    rule_table(("CS-DUP",), "No duplicate blocks were found at the configured minimum size.")
    add("<h2>Unused imports</h2>")
    unused_scope = (files["import_count"].notna()).sum() if "import_count" in files else 0
    if unused_scope == 0:
        add('<p class="mut">Not measured: no Python files were analysed.</p>')
    else:
        rule_table(("CS-IMP",), "No unused imports were found in the Python files.")

    add(f"<h2>All findings ({total_findings})</h2>")
    shown = findings.head(max_findings)
    add(_table([("Severity", False), ("Rule", False), ("Location", False), ("Description", False)],
               [[f'<span class="tag {_e(r.severity)}">{_e(r.severity)}</span>', _e(r.rule), _loc(r.path, r.line), _e(r.message)]
                for r in shown.itertuples()], "No findings."))
    if total_findings > max_findings:
        add(f'<p class="mut">Showing the first {max_findings} of {total_findings} (most severe first). '
            "The JSON and CSV exports contain every finding.</p>")

    add("<h2>Code quality recommendations</h2>")
    recs = run.get("improvements") or []
    if recs:
        add("<ol>" + "".join(
            f"<li><b>{_e(i['title'])}</b><br>{_e(i['detail'])}"
            + (f"<br><span class='mut'>Examples: {', '.join('<code>' + _e(x) + '</code>' for x in i.get('locations', [])[:5])}</span>"
               if i.get("locations") else "") + "</li>"
            for i in recs) + "</ol>")
    else:
        add('<p class="mut">No recommendations: the analysis produced no findings that map to a suggested improvement.</p>')

    add("<h2>Import graph</h2>")
    g = bundle.graph
    if g is None:
        add('<p class="mut">Not collected for this analysis (saved by an analyzer older than 0.4.0).</p>')
    else:
        add(f"<p>{len(g['edges'])} internal import edge(s) between {g['python_files']} Python file(s); "
            f"{sum(g['external_modules'].values())} import statement(s) refer to external modules; "
            f"{g['unresolved_relative']} relative import(s) could not be resolved.</p>")

    add("<h2>Tool status</h2>")
    add(_table([("Tool", False), ("State", False), ("Version", False), ("Detail", False)],
               [[_e(t["name"]), _e(t["state"]), _e(t.get("version") or "n/a"), _e(t.get("detail") or "")]
                for t in run.get("tool_statuses", [])], "No tool status was saved."))

    add("<h2>Analyzer limitations</h2>")
    specific = run_limitations(run, bundle.categories, g)
    if specific:
        add("<p><b>In this analysis</b></p><ul>" + "".join(f"<li>{_e(x)}</li>" for x in specific) + "</ul>")
    add("<p><b>In general</b></p><ul>" + "".join(f"<li>{_e(x)}</li>" for x in GENERAL) + "</ul>")

    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'\">"
        f"<title>{_e(repo['name'])} - CodeScope report</title><style>{_CSS}</style></head>"
        f"<body><main>{''.join(parts)}</main></body></html>"
    )


def file_stem(bundle: RunBundle) -> str:
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in str(bundle.repository["name"])).strip("-") or "repo"
    stamp = parse_ts(bundle.run.get("started_at"))
    return f"codescope-{safe}-{stamp.strftime('%Y%m%d-%H%M') if stamp else bundle.run_id}"
