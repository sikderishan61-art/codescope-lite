"""Graph metrics over the saved import edges: fan-in/out, cycles and a layered layout."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import pandas as pd


def strongly_connected_components(nodes: list[str], edges: list[tuple[str, str]]) -> list[list[str]]:
    """Tarjan, iterative (import graphs can be deep). Returns only components with more than one node."""
    adj: dict[str, list[str]] = defaultdict(list)
    for a, b in edges:
        adj[a].append(b)
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    result: list[list[str]] = []
    counter = 0
    for root in nodes:
        if root in index:
            continue
        work: list[tuple[str, int]] = [(root, 0)]
        while work:
            node, i = work.pop()
            if i == 0:
                index[node] = low[node] = counter
                counter += 1
                stack.append(node)
                on_stack.add(node)
            recurse = False
            neighbours = adj.get(node, [])
            for j in range(i, len(neighbours)):
                nxt = neighbours[j]
                if nxt not in index:
                    work.append((node, j + 1))
                    work.append((nxt, 0))
                    recurse = True
                    break
                if nxt in on_stack:
                    low[node] = min(low[node], index[nxt])
            if recurse:
                continue
            if low[node] == index[node]:
                comp = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    comp.append(w)
                    if w == node:
                        break
                if len(comp) > 1:
                    result.append(sorted(comp))
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
    return sorted(result, key=lambda c: (-len(c), c))


def node_table(graph: dict[str, Any]) -> pd.DataFrame:
    """One row per parsed Python file: fan_in (files importing it), fan_out, in_cycle."""
    edges = [(e["source"], e["target"]) for e in graph["edges"]]
    nodes = sorted(set(graph["nodes"]) | {n for e in edges for n in e})
    fan_in: dict[str, int] = defaultdict(int)
    fan_out: dict[str, int] = defaultdict(int)
    for a, b in edges:
        fan_out[a] += 1
        fan_in[b] += 1
    cyc = {n for comp in strongly_connected_components(nodes, edges) for n in comp}
    return pd.DataFrame(
        {"path": nodes, "fan_in": [fan_in[n] for n in nodes], "fan_out": [fan_out[n] for n in nodes],
         "in_cycle": [n in cyc for n in nodes]}
    )


def layered_layout(nodes: list[str], edges: list[tuple[str, str]]) -> dict[str, tuple[float, float]]:
    """Deterministic left-to-right layout. A file sits one column right of the files it imports
    (cycles are collapsed first so they share a column). It is a reading aid, not a measurement."""
    comps = strongly_connected_components(nodes, edges)
    comp_of = {n: i for i, comp in enumerate(comps) for n in comp}
    rep = {n: (f"__scc{comp_of[n]}" if n in comp_of else n) for n in nodes}
    dag: dict[str, set[str]] = defaultdict(set)
    for a, b in edges:
        if rep[a] != rep[b]:
            dag[rep[a]].add(rep[b])
    depth: dict[str, int] = {}

    def depth_of(n: str) -> int:
        # longest chain of imports below n; iterative post-order to stay safe on deep graphs
        stack = [n]
        while stack:
            cur = stack[-1]
            if cur in depth:
                stack.pop()
                continue
            pending = [m for m in dag.get(cur, ()) if m not in depth]
            if pending:
                stack.extend(pending)
            else:
                depth[cur] = 1 + max((depth[m] for m in dag.get(cur, ())), default=-1)
                stack.pop()
        return depth[n]

    max_depth = max((depth_of(rep[n]) for n in nodes), default=0)
    columns: dict[int, list[str]] = defaultdict(list)
    for n in sorted(nodes):
        columns[max_depth - depth[rep[n]]].append(n)  # importers on the left, leaves on the right
    pos: dict[str, tuple[float, float]] = {}
    for col, members in columns.items():
        for row, n in enumerate(members):
            pos[n] = (float(col), -float(row) + (len(members) - 1) / 2)
    return pos
