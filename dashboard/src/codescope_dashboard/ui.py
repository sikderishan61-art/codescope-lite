"""Streamlit pages. All numbers shown here come from `RunBundle`; where a value was not measured the page
says so instead of showing zero."""

from __future__ import annotations

import re

import streamlit as st

from codescope_dashboard import charts, report
from codescope_dashboard.compare import Comparison, ComparisonError, compare_runs
from codescope_dashboard.depgraph import node_table, strongly_connected_components
from codescope_dashboard.limits import GENERAL, run_limitations
from codescope_dashboard.store import RunBundle, Store, StoreError, resolve_db_path

NOT_MEASURED = "not measured"
_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+\-.!|<>~$:&])")


def esc(value: object) -> str:
    """Escape text that came from an analysed repository (file paths, names, tool messages) before it is
    placed in Markdown. Streamlit renders Markdown images and links, so an unescaped name such as
    `![x](https://host/p.png)` would make the viewer's browser load an external URL."""
    return _MD_SPECIAL.sub(r"\\\1", str(value))


def _plot(fig, key: str) -> None:
    st.plotly_chart(fig, use_container_width=True, key=key, config={"displaylogo": False})


def _missing(text: str) -> None:
    st.info(text, icon=":material/info:")


def _fmt(value, digits: int = 0) -> str:
    if value is None or value != value:
        return NOT_MEASURED
    return f"{value:,.{digits}f}"


@st.cache_data(show_spinner=False)
def _load(db: str, run_id: str, version: float) -> RunBundle:  # version = db mtime, busts the cache on change
    store = Store(db)
    try:
        return store.load(run_id)
    finally:
        store.close()


# ------------------------------------------------------------------------------------- pages
def overview(b: RunBundle) -> None:
    run, repo = b.run, b.repository
    if run["degraded"]:
        st.warning("This analysis is incomplete: some tools or score categories were not measured. "
                   "Missing values are labelled and excluded from the score. See Limitations in the Export tab.",
                   icon=":material/warning:")
    c = st.columns(5)
    c[0].metric("Code Health", _fmt(run.get("health_score"), 1) if run.get("health_score") is not None else "not scored",
                help=(run.get("health") or {}).get("method"))
    c[1].metric("Grade", run.get("health_grade") or "n/a")
    c[2].metric("Files analysed", _fmt(run.get("files_analyzed")))
    c[3].metric("Source lines", _fmt(run.get("loc")))
    c[4].metric("Findings", _fmt(run.get("issues_found")))

    st.subheader("Repository and analysis")
    left, right = st.columns(2)
    left.markdown(
        f"**Repository** {esc(repo['name'])}  \n**Source** {esc(repo['source_kind'])} ({esc(repo['provider'])})  \n"
        f"**Location** {esc(repo['url'])}  \n"
        f"**Branch** {esc(run.get('branch') or repo.get('default_branch') or 'not recorded')}  \n"
        f"**Commit** {esc(run.get('commit_sha') or 'not recorded')}")
    right.markdown(
        f"**Analysis** {esc(run['id'])}  \n**Started** {esc(report.fmt_ts(run.get('started_at')))}  \n"
        f"**Finished** {esc(report.fmt_ts(run.get('finished_at')))}  \n"
        f"**Duration** {(run['duration_ms'] / 1000):.1f} s  \n**Analyzer** {esc(run.get('engine_version') or 'not recorded')}"
        if run.get("duration_ms") is not None else
        f"**Analysis** {esc(run['id'])}  \n**Started** {esc(report.fmt_ts(run.get('started_at')))}")

    left, right = st.columns(2)
    with left:
        fig = charts.language_distribution(run.get("languages") or {}, b.files)
        _plot(fig, "lang") if fig else _missing("No language data was saved for this analysis.")
    with right:
        fig = charts.severity_breakdown(b.findings)
        _plot(fig, "sev") if fig else st.success("No findings were reported.", icon=":material/check_circle:")

    st.subheader("Code Health score")
    st.caption((run.get("health") or {}).get("method") or "")
    if b.categories:
        import pandas as pd

        table = pd.DataFrame([{
            "Category": cat["label"],
            "Score": f"{cat['score']:.1f}" if cat.get("measured") else NOT_MEASURED,
            "Weight": cat["weight"],
            "Effective weight": f"{cat['effective_weight']:.2f}" if cat.get("measured") else "excluded",
            "Status": "measured" if cat.get("measured") else "not measured (excluded)",
            "Formula": cat["formula"], "Result": cat["summary"],
        } for cat in b.categories])
        st.dataframe(table, hide_index=True, use_container_width=True)
    fig = charts.findings_by_category(b.findings)
    if fig:
        _plot(fig, "cat")


def complexity(b: RunBundle) -> None:
    if b.functions.empty:
        _missing("Complexity was not measured: no Python functions were found. "
                 "JavaScript and TypeScript complexity is not analysed.")
        return
    total_py = int((b.files["language"] == "python").sum())
    st.caption(f"{len(b.functions)} functions and {len(b.classes)} classes in {total_py} Python files. "
               "Cyclomatic complexity from Radon; cognitive complexity from the CodeScope AST analyzer.")
    left, right = st.columns(2)
    with left:
        _plot(charts.complexity_distribution(b.functions), "cx")
    with right:
        _plot(charts.cognitive_distribution(b.functions), "cog")
    metric = st.radio("Rank functions by", ["cyclomatic", "cognitive"], horizontal=True, key="rank_metric")
    _plot(charts.top_functions(b.functions, metric), "topfn")
    st.dataframe(
        b.functions.sort_values([metric, "loc"], ascending=False)[
            ["qualname", "path", "line", "cyclomatic", "cyclomatic_rank", "cognitive", "max_nesting", "params", "loc"]],
        hide_index=True, use_container_width=True, height=320)
    if not b.classes.empty:
        with st.expander(f"Classes ({len(b.classes)})"):
            st.dataframe(b.classes[["name", "path", "line", "methods", "cyclomatic", "loc"]]
                         .sort_values("cyclomatic", ascending=False), hide_index=True, use_container_width=True)


def _findings_table(df, key: str, columns=("severity", "rule", "path", "line", "message")) -> None:
    st.dataframe(df[list(columns)], hide_index=True, use_container_width=True, height=min(420, 40 + 35 * max(len(df), 1)),
                 key=key)


def findings(b: RunBundle) -> None:
    df = b.findings
    if df.empty:
        st.success("No findings were reported for this analysis.", icon=":material/check_circle:")
        return
    c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.2, 2])
    sev = c1.multiselect("Severity", list(charts.SEVERITIES), default=list(charts.SEVERITIES), key="f_sev")
    cat = c2.multiselect("Category", sorted(df["category"].unique()), key="f_cat")
    tool = c3.multiselect("Tool", sorted(df["tool"].unique()), key="f_tool")
    text = c4.text_input("Search path, rule or message", key="f_text")
    view = df[df["severity"].isin(sev)]
    if cat:
        view = view[view["category"].isin(cat)]
    if tool:
        view = view[view["tool"].isin(tool)]
    if text:
        needle = text.lower()
        view = view[view[["path", "rule", "message"]].apply(lambda s: s.str.lower().str.contains(needle, regex=False)).any(axis=1)]
    st.caption(f"{len(view)} of {len(df)} findings")
    _findings_table(view, "all_findings")
    st.download_button("Download these findings as CSV", report.findings_csv(view), f"{report.file_stem(b)}-findings.csv",
                       "text/csv", key="csv_filtered")

    st.subheader("Duplicate code")
    st.caption("Textual similarity only. Identical or structurally identical tokens do not prove the code behaves "
               "the same or should change together.")
    dups = df[df["rule"].str.startswith("CS-DUP")]
    if dups.empty:
        st.write("No duplicate blocks at the configured minimum size.")
    else:
        rows = []
        for r in dups.itertuples():
            locs = r.data.get("locations", [])
            rows.append({"severity": r.severity, "match": "same text" if r.rule == "CS-DUP001" else "same structure, names ignored",
                         "lines": r.data.get("code_lines"), "copies": len(locs),
                         "locations": "; ".join(f"{x['path']}:{x['start_line']}-{x['end_line']}" for x in locs)})
        import pandas as pd

        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    fig = charts.per_file_counts(b.files, "duplicated_lines", "Duplicated lines per file")
    if fig:
        _plot(fig, "dupfile")

    st.subheader("Unused imports")
    py_files = b.files["import_count"].notna().sum()
    if py_files == 0:
        _missing("Unused imports were not measured: no Python files were analysed.")
    else:
        unused = df[df["rule"] == "CS-IMP001"]
        st.caption(f"Python files only ({py_files} analysed). Unused imports in `__init__.py` are reported as info "
                   "(probable re-exports) and are not counted in the score.")
        if unused.empty:
            st.write("No unused imports found.")
        else:
            _findings_table(unused, "unused", ("severity", "path", "line", "message"))
            fig = charts.per_file_counts(b.files, "unused_imports", "Unused imports per file")
            if fig:
                _plot(fig, "unusedfile")


def files_tab(b: RunBundle) -> None:
    f = b.files
    st.caption("File-level metrics as measured. There is no per-file health score: the Code Health score "
               "is computed for the repository as a whole.")
    no_mi = int(f["maintainability_index"].isna().sum())
    left, right = st.columns(2)
    with left:
        fig = charts.file_findings(b.findings)
        _plot(fig, "filef") if fig else st.success("No findings in any file.", icon=":material/check_circle:")
    with right:
        fig = charts.maintainability_scatter(f)
        if fig:
            _plot(fig, "mi")
            if no_mi:
                st.caption(f"{no_mi} file(s) have no maintainability index (non-Python or unparsable) and are not plotted.")
        else:
            _missing("Maintainability index was not measured for any file (Python only).")
    counts = b.findings.groupby("path").size() if not b.findings.empty else None
    table = f[["path", "language", "sloc", "function_count", "cyclomatic_max", "maintainability_index",
               "maintainability_rank", "unused_imports", "duplicated_lines"]].copy()
    table.insert(2, "findings", table["path"].map(counts).fillna(0).astype(int) if counts is not None else 0)
    st.dataframe(table, hide_index=True, use_container_width=True, height=420,
                 column_config={"maintainability_index": st.column_config.NumberColumn("MI", format="%.1f"),
                                "cyclomatic_max": "max CC", "function_count": "functions", "sloc": "source lines"})
    st.caption("Empty cells: not measured for that file (complexity, MI and imports are Python only).")
    parse_errors = f[f["parse_error"].notna()]
    if not parse_errors.empty:
        st.warning("Files that could not be parsed: " + ", ".join(esc(p) for p in parse_errors["path"]), icon=":material/error:")


def dependencies(b: RunBundle) -> None:
    g = b.graph
    if g is None:
        _missing("Not collected for this analysis. It was saved by an analyzer older than 0.4.0; "
                 "run a new analysis to collect import data.")
        return
    st.caption("Python imports that resolve to a file inside this repository. JavaScript/TypeScript imports are not "
               "resolved. Imports that do not resolve are counted, not drawn.")
    if g["python_files"] == 0:
        _missing("No Python files were analysed, so there is no import data.")
        return
    nodes = node_table(g)
    cycles = strongly_connected_components(list(nodes["path"]), [(e["source"], e["target"]) for e in g["edges"]])
    c = st.columns(4)
    c[0].metric("Python files", g["python_files"])
    c[1].metric("Internal import edges", len(g["edges"]))
    c[2].metric("Import cycles", len(cycles))
    c[3].metric("Unresolved relative imports", g["unresolved_relative"])
    fig, note = charts.dependency_graph(g)
    if fig is None:
        st.write("No file in this repository imports another repository file.")
    else:
        _plot(fig, "graph")
        if note:
            st.caption(note)
    left, right = st.columns(2)
    with left:
        fig = charts.fan_bar(nodes, "fan_in", "Most imported files")
        if fig:
            _plot(fig, "fanin")
    with right:
        fig = charts.fan_bar(nodes, "fan_out", "Files with the most imports")
        if fig:
            _plot(fig, "fanout")
    if cycles:
        st.subheader("Import cycles")
        for comp in cycles:
            st.code("\n".join(comp), language=None)
    with st.expander("External modules"):
        std = set(g["stdlib_modules"])
        import pandas as pd

        ext = pd.DataFrame([{"module": k, "import statements": v, "kind": "standard library" if k in std else "third-party or unresolved"}
                            for k, v in g["external_modules"].items()])
        st.dataframe(ext, hide_index=True, use_container_width=True) if not ext.empty else st.write("None.")


def history(store: Store, repo: dict, current: RunBundle | None, db: str, version: float) -> None:
    runs = store.runs(repo["id"])
    if not runs:
        _missing("No analyses are saved for this repository.")
        return
    import pandas as pd

    table = pd.DataFrame([{
        "id": r["id"], "started": report.fmt_ts(r["started_at"]), "status": r["status"],
        "score": r["health_score"], "grade": r["health_grade"], "files": r["files_analyzed"], "findings": r["issues_found"],
        "commit": (r.get("commit_sha") or "—")[:10], "analyzer": r.get("engine_version") or "?",
        "degraded": r["degraded"], "error": r.get("error_message") or "",
    } for r in runs])
    st.dataframe(table, hide_index=True, use_container_width=True)
    fig = charts.score_history(runs)
    if fig:
        _plot(fig, "hist")
        st.caption("Scores are the values recorded by each run. Runs may use different analyzer versions or settings, "
                   "and commits are not necessarily consecutive, so this is not a continuous trend.")
    else:
        st.caption("A score chart appears once two successful analyses are saved. Nothing is estimated in between.")

    st.subheader("Compare two analyses")
    good = [r for r in runs if r["status"] == "succeeded"]
    if len(good) < 2:
        _missing("Comparison needs two successful analyses of this repository.")
        return
    label = {r["id"]: f"{report.fmt_ts(r['started_at'])}  ·  {r['id']}  ·  score {_fmt(r['health_score'], 1)}" for r in good}
    ids = list(label)
    c1, c2 = st.columns(2)
    base_id = c1.selectbox("Baseline (earlier)", ids, index=len(ids) - 1, format_func=label.get, key="cmp_a")
    cur_id = c2.selectbox("Current (later)", ids, index=0, format_func=label.get, key="cmp_b")
    try:
        result = compare_runs(_load(db, base_id, version), _load(db, cur_id, version))
    except ComparisonError as exc:
        st.warning(str(exc), icon=":material/compare_arrows:")
        return
    _comparison(result)


def _comparison(r: Comparison) -> None:
    for caveat in r.caveats:
        st.caption(f":material/info: {esc(caveat)}")
    delta = r.score_delta
    c = st.columns(3)
    c[0].metric("Baseline score", _fmt(r.score_before, 1))
    c[1].metric("Current score", _fmt(r.score_after, 1), delta=None if delta is None else f"{delta:+.1f}")
    c[2].metric("Findings", _fmt(r.totals.set_index("metric").loc["Findings", "after"]),
                delta=_delta_text(r.totals.set_index("metric").loc["Findings", "delta"]), delta_color="inverse")
    left, right = st.columns(2)
    with left:
        fig = charts.category_comparison(r.categories)
        if fig:
            _plot(fig, "cmpcat")
    with right:
        _plot(charts.severity_comparison(r.severity), "cmpsev")
    st.dataframe(r.totals, hide_index=True, use_container_width=True)
    st.markdown(f"**{len(r.new_findings)} new** · **{len(r.resolved_findings)} resolved** · {r.unchanged_count} unchanged")
    st.caption("Findings are matched by rule, file and subject, ignoring line numbers, so moved code is not counted as new.")
    t1, t2, t3, t4 = st.tabs(["New findings", "Resolved findings", "Changed functions", "Files added or removed"])
    with t1:
        st.dataframe(r.new_findings, hide_index=True, use_container_width=True) if len(r.new_findings) else st.write("None.")
    with t2:
        st.dataframe(r.resolved_findings, hide_index=True, use_container_width=True) if len(r.resolved_findings) else st.write("None.")
    with t3:
        st.dataframe(r.changed_functions, hide_index=True, use_container_width=True) if len(r.changed_functions) else st.write(
            "No function present in both analyses changed complexity.")
    with t4:
        st.write("Added:", r.files_added or "none")
        st.write("Removed:", r.files_removed or "none")


def _delta_text(value) -> str | None:
    if value is None or value != value:
        return None
    return None if int(value) == 0 else f"{int(value):+d}"


def export_tab(b: RunBundle) -> None:
    stem = report.file_stem(b)
    st.caption("Exports contain exactly what is saved for this analysis. The timestamp inside is the analysis "
               "time; the export time is recorded separately.")
    c = st.columns(3)
    c[0].download_button("Download HTML report", report.build_html(b), f"{stem}.html", "text/html",
                         use_container_width=True, key="dl_html")
    c[1].download_button("Download JSON results", report.to_json(b), f"{stem}.json", "application/json",
                         use_container_width=True, key="dl_json")
    c[2].download_button("Download findings CSV", report.findings_csv(b.findings), f"{stem}-findings.csv", "text/csv",
                         use_container_width=True, key="dl_csv")
    st.subheader("Tool status")
    tools = b.run.get("tool_statuses", [])
    if tools:
        import pandas as pd

        st.dataframe(pd.DataFrame(tools), hide_index=True, use_container_width=True)
    else:
        st.write("No tool status was saved.")
    st.subheader("Recommendations")
    recs = b.run.get("improvements") or []
    for rec in recs:
        with st.expander(esc(rec["title"])):
            st.text(rec["detail"])
            if rec.get("locations"):
                st.code("\n".join(rec["locations"][:8]), language=None)
    if not recs:
        st.write("No recommendations were generated for this analysis.")
    st.subheader("Limitations")
    for item in run_limitations(b.run, b.categories, b.graph):
        st.markdown(f"- **This analysis:** {esc(item)}")
    for item in GENERAL:
        st.markdown(f"- {item}")


# ------------------------------------------------------------------------------------- entry
def main() -> None:
    st.set_page_config(page_title="CodeScope dashboard", page_icon=":material/analytics:", layout="wide")
    st.title("CodeScope")
    try:
        path = resolve_db_path()
        store = Store(path)
    except StoreError as exc:
        st.error(esc(exc), icon=":material/database_off:")
        st.stop()
    version = path.stat().st_mtime
    repos = store.repositories()
    if not repos:
        _missing("The database has no repositories yet. Add one in the web UI or run "
                 "`python -m app.cli analyze PATH` from the backend folder.")
        st.stop()

    with st.sidebar:
        st.header("Analysis")
        repo = st.selectbox("Repository", repos, format_func=lambda r: r["name"], key="repo")
        runs = [r for r in store.runs(repo["id"]) if r["status"] == "succeeded"]
        if not runs:
            st.caption("No successful analysis yet. Failed runs are listed under History.")
        run_choice = st.selectbox(
            "Saved analysis", runs, key=f"run_{repo['id']}", disabled=not runs,
            format_func=lambda r: f"{report.fmt_ts(r['started_at'])} · {r['id']}") if runs else None
        st.caption(f"Database: {esc(path)}  \nOpened read-only.")

    bundle = _load(str(path), run_choice["id"], version) if run_choice else None
    st.caption(f"**{esc(repo['name'])}**" + (f" · analysed {esc(report.fmt_ts(bundle.run['started_at']))}" if bundle else ""))
    tabs = st.tabs(["Overview", "Complexity", "Findings", "Files", "Dependencies", "History and compare", "Report and export"])
    pages = (overview, complexity, findings, files_tab, dependencies)
    for tab, page in zip(tabs[:5], pages, strict=True):
        with tab:
            if bundle is None:
                _missing("Select a repository with a successful analysis.")
            else:
                page(bundle)
    with tabs[5]:
        history(store, repo, bundle, str(path), version)
    with tabs[6]:
        export_tab(bundle) if bundle else _missing("Select a repository with a successful analysis.")
    store.close()
