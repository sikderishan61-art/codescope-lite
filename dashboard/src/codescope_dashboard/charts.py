"""Plotly figures. Each builder returns None when the data it needs was not measured, so the page can
show an explicit "not measured" message instead of an empty or invented chart. Every trace is built
directly from saved rows."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.graph_objects as go

from codescope_dashboard.depgraph import layered_layout, node_table

SEVERITY_COLORS = {"critical": "#e5484d", "serious": "#f76b15", "warning": "#e5b800", "info": "#6e8aa6"}
SEVERITIES = tuple(SEVERITY_COLORS)
ACCENT = "#4f8cff"
RANKS = (("A (1-5)", 1, 5), ("B (6-10)", 6, 10), ("C (11-20)", 11, 20),
         ("D (21-30)", 21, 30), ("E (31-40)", 31, 40), ("F (41+)", 41, None))
MAX_GRAPH_NODES = 120


def _style(fig: go.Figure, height: int = 340, **layout: Any) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=36, b=8), template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(size=12), **layout,
    )
    return fig


def severity_breakdown(findings: pd.DataFrame) -> go.Figure | None:
    if findings.empty:
        return None
    counts = findings["severity"].value_counts()
    sev = [s for s in SEVERITIES if counts.get(s, 0)]
    fig = go.Figure(go.Bar(
        x=[int(counts[s]) for s in sev], y=sev, orientation="h", marker_color=[SEVERITY_COLORS[s] for s in sev],
        text=[int(counts[s]) for s in sev], textposition="outside",
        hovertemplate="%{y}: %{x} findings<extra></extra>",
    ))
    fig.update_yaxes(autorange="reversed")
    return _style(fig, 220, title="Findings by severity", showlegend=False)


def findings_by_category(findings: pd.DataFrame) -> go.Figure | None:
    if findings.empty:
        return None
    table = findings.groupby(["category", "severity"]).size().unstack(fill_value=0)
    fig = go.Figure()
    for sev in SEVERITIES:
        if sev in table:
            fig.add_bar(name=sev, x=table.index.tolist(), y=table[sev].tolist(), marker_color=SEVERITY_COLORS[sev])
    fig.update_layout(barmode="stack")
    return _style(fig, 300, title="Findings by category and severity")


def language_distribution(languages: dict[str, int], files: pd.DataFrame) -> go.Figure | None:
    if not languages:
        return None
    names = sorted(languages, key=lambda k: -languages[k])
    counts = files["language"].value_counts() if not files.empty else {}
    fig = go.Figure(go.Bar(
        x=[languages[n] for n in names], y=names, orientation="h", marker_color=ACCENT,
        customdata=[[int(counts.get(n, 0))] for n in names],
        hovertemplate="%{y}: %{x:,} source lines in %{customdata[0]} files<extra></extra>",
    ))
    fig.update_yaxes(autorange="reversed")
    return _style(fig, 60 + 46 * len(names), title="Source lines by language", showlegend=False)


def rank_buckets(cyclomatic: pd.Series) -> list[tuple[str, int]]:
    out = []
    for label, lo, hi in RANKS:
        mask = cyclomatic >= lo if hi is None else (cyclomatic >= lo) & (cyclomatic <= hi)
        out.append((label, int(mask.sum())))
    return out


def complexity_distribution(functions: pd.DataFrame) -> go.Figure | None:
    if functions.empty:
        return None
    buckets = rank_buckets(functions["cyclomatic"])
    fig = go.Figure(go.Bar(
        x=[b[0] for b in buckets], y=[b[1] for b in buckets], marker_color=ACCENT, text=[b[1] for b in buckets],
        textposition="outside", hovertemplate="%{x}: %{y} functions<extra></extra>",
    ))
    fig.update_yaxes(title="functions")
    fig.update_xaxes(title="cyclomatic complexity (Radon rank)")
    return _style(fig, 320, title="Cyclomatic complexity distribution", showlegend=False)


def cognitive_distribution(functions: pd.DataFrame) -> go.Figure | None:
    if functions.empty:
        return None
    fig = go.Figure(go.Histogram(x=functions["cognitive"].tolist(), marker_color=ACCENT,
                                 hovertemplate="cognitive %{x}: %{y} functions<extra></extra>"))
    fig.update_yaxes(title="functions")
    fig.update_xaxes(title="cognitive complexity")
    return _style(fig, 320, title="Cognitive complexity distribution", showlegend=False)


def top_functions(functions: pd.DataFrame, metric: str = "cyclomatic", n: int = 15) -> go.Figure | None:
    if functions.empty:
        return None
    top = functions.sort_values([metric, "loc"], ascending=False).head(n)
    labels = [f"{r.qualname}  ({r.path}:{r.line})" for r in top.itertuples()]
    fig = go.Figure(go.Bar(
        x=top[metric].tolist(), y=labels, orientation="h", marker_color=ACCENT,
        hovertemplate="%{y}<br>" + metric + " %{x}<extra></extra>",
    ))
    fig.update_yaxes(autorange="reversed")
    return _style(fig, 90 + 26 * len(top), title=f"Most complex functions by {metric} complexity",
                  showlegend=False)


def per_file_counts(files: pd.DataFrame, column: str, title: str, n: int = 15) -> go.Figure | None:
    """Bar of a per-file count (duplicated lines, unused imports). None when nothing to show."""
    if files.empty or column not in files:
        return None
    data = files[files[column].fillna(0) > 0].sort_values(column, ascending=False).head(n)
    if data.empty:
        return None
    fig = go.Figure(go.Bar(x=data[column].astype(int).tolist(), y=data["path"].tolist(), orientation="h",
                           marker_color=ACCENT, hovertemplate="%{y}: %{x}<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    return _style(fig, 90 + 26 * len(data), title=title, showlegend=False)


def file_findings(findings: pd.DataFrame, n: int = 15) -> go.Figure | None:
    if findings.empty:
        return None
    table = findings.groupby(["path", "severity"]).size().unstack(fill_value=0)
    table["_t"] = table.sum(axis=1)
    table = table.sort_values("_t", ascending=False).head(n).drop(columns="_t")
    fig = go.Figure()
    for sev in SEVERITIES:
        if sev in table:
            fig.add_bar(name=sev, y=table.index.tolist(), x=table[sev].tolist(), orientation="h",
                        marker_color=SEVERITY_COLORS[sev])
    fig.update_layout(barmode="stack")
    fig.update_yaxes(autorange="reversed")
    return _style(fig, 90 + 26 * len(table), title="Files with the most findings")


def maintainability_scatter(files: pd.DataFrame) -> go.Figure | None:
    """Maintainability index (Python files only) against source size. Files without an index are omitted
    from the plot and counted by the caller."""
    data = files[files["maintainability_index"].notna()]
    if data.empty:
        return None
    fig = go.Figure(go.Scatter(
        x=data["sloc"].tolist(), y=data["maintainability_index"].tolist(), mode="markers",
        marker=dict(size=9, color=ACCENT, line=dict(width=1, color="#0b0d12")),
        text=data["path"].tolist(), hovertemplate="%{text}<br>%{x} source lines, MI %{y:.1f}<extra></extra>",
    ))
    fig.update_xaxes(title="source lines")
    fig.update_yaxes(title="maintainability index (0-100, higher is better)", range=[0, 100])
    return _style(fig, 340, title="Maintainability index per Python file", showlegend=False)


def score_history(runs: list[dict[str, Any]]) -> go.Figure | None:
    """Recorded Code Health scores of saved, successful runs, oldest first. Needs two points to be a trend."""
    pts = [r for r in runs if r["status"] == "succeeded" and r.get("health_score") is not None]
    if len(pts) < 2:
        return None
    pts = sorted(pts, key=lambda r: (str(r["started_at"]), r["id"]))
    fig = go.Figure(go.Scatter(
        x=[str(r["started_at"]) for r in pts], y=[r["health_score"] for r in pts], mode="lines+markers",
        marker=dict(size=9, color=ACCENT), line=dict(color=ACCENT, width=2),
        text=[f"{r['id']}<br>commit {(r.get('commit_sha') or 'not recorded')[:8]}<br>analyzer {r.get('engine_version') or '?'}"
              for r in pts],
        hovertemplate="%{x}<br>score %{y}<br>%{text}<extra></extra>",
    ))
    fig.update_yaxes(title="recorded health score", range=[0, 100])
    return _style(fig, 300, title="Recorded health score of saved analyses", showlegend=False)


def category_comparison(categories: pd.DataFrame) -> go.Figure | None:
    data = categories[categories["before"].notna() | categories["after"].notna()]
    if data.empty:
        return None
    fig = go.Figure()
    for name, col, color in (("Baseline", "before", "#6e8aa6"), ("Current", "after", ACCENT)):
        values = [None if pd.isna(v) else float(v) for v in data[col]]
        fig.add_bar(name=name, x=data["label"].tolist(), y=values, marker_color=color,
                    text=["not measured" if v is None else f"{v:.0f}" for v in values], textposition="outside")
    fig.update_layout(barmode="group")
    fig.update_yaxes(range=[0, 115], title="category score")
    return _style(fig, 340, title="Score categories (0 is a measured zero; 'not measured' is excluded from the score)")


def severity_comparison(severity: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(name="Baseline", x=severity["severity"].tolist(), y=severity["before"].tolist(), marker_color="#6e8aa6")
    fig.add_bar(name="Current", x=severity["severity"].tolist(), y=severity["after"].tolist(), marker_color=ACCENT)
    fig.update_layout(barmode="group")
    return _style(fig, 280, title="Findings by severity")


def dependency_graph(graph: dict[str, Any]) -> tuple[go.Figure | None, str | None]:
    """Layered import graph. Returns (figure, note); the note says when only part of the graph is drawn."""
    edges = [(e["source"], e["target"]) for e in graph["edges"]]
    if not edges:
        return None, None
    table = node_table(graph).set_index("path")
    connected = sorted({n for e in edges for n in e})
    note = None
    if len(connected) > MAX_GRAPH_NODES:
        degree = (table["fan_in"] + table["fan_out"]).loc[connected].sort_values(ascending=False)
        keep = set(degree.head(MAX_GRAPH_NODES).index)
        note = (f"Showing the {MAX_GRAPH_NODES} most connected of {len(connected)} files that take part in an import. "
                "Use the tables for the rest.")
        edges = [(a, b) for a, b in edges if a in keep and b in keep]
        connected = sorted(keep)
    pos = layered_layout(connected, edges)
    cyc = set(table.index[table["in_cycle"]])
    ex: list[float | None] = []
    ey: list[float | None] = []
    for a, b in edges:
        ex += [pos[a][0], pos[b][0], None]
        ey += [pos[a][1], pos[b][1], None]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ex, y=ey, mode="lines", line=dict(width=1, color="rgba(150,160,180,.45)"),
                             hoverinfo="skip", name="imports"))
    for in_cycle, color, name in ((False, ACCENT, "file"), (True, SEVERITY_COLORS["serious"], "in an import cycle")):
        names = [n for n in connected if (n in cyc) == in_cycle]
        if not names:
            continue
        fig.add_trace(go.Scatter(
            x=[pos[n][0] for n in names], y=[pos[n][1] for n in names], mode="markers", name=name,
            marker=dict(size=[9 + 3 * min(int(table.loc[n, "fan_in"]), 8) for n in names], color=color,
                        line=dict(width=1, color="#0b0d12")),
            text=names, customdata=[[int(table.loc[n, "fan_in"]), int(table.loc[n, "fan_out"])] for n in names],
            hovertemplate="%{text}<br>imported by %{customdata[0]} files, imports %{customdata[1]}<extra></extra>",
        ))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _style(fig, 460, title="Import graph (left: importing files, right: imported files)"), note


def fan_bar(nodes: pd.DataFrame, column: str, title: str, n: int = 12) -> go.Figure | None:
    data = nodes[nodes[column] > 0].sort_values(column, ascending=False).head(n)
    if data.empty:
        return None
    fig = go.Figure(go.Bar(x=data[column].tolist(), y=data["path"].tolist(), orientation="h", marker_color=ACCENT,
                           hovertemplate="%{y}: %{x} files<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    return _style(fig, 90 + 26 * len(data), title=title, showlegend=False)
