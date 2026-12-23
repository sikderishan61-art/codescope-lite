from __future__ import annotations

from codescope_dashboard.depgraph import layered_layout, node_table, strongly_connected_components


def test_scc_finds_only_real_cycles():
    nodes = list("abcdef")
    edges = [("a", "b"), ("b", "c"), ("c", "a"), ("c", "d"), ("d", "e"), ("e", "d"), ("f", "f")]
    assert strongly_connected_components(nodes, edges) == [["a", "b", "c"], ["d", "e"]]
    assert strongly_connected_components(["x", "y"], [("x", "y")]) == []


def test_scc_handles_a_very_deep_chain_without_recursion_error():
    nodes = [str(i) for i in range(5000)]
    edges = [(str(i), str(i + 1)) for i in range(4999)] + [("4999", "0")]
    comps = strongly_connected_components(nodes, edges)
    assert len(comps) == 1 and len(comps[0]) == 5000


def test_layout_puts_importers_left_of_imported_files():
    pos = layered_layout(["main", "mid", "leaf"], [("main", "mid"), ("mid", "leaf")])
    assert pos["main"][0] < pos["mid"][0] < pos["leaf"][0]


def test_layout_keeps_a_cycle_in_one_column():
    pos = layered_layout(["a", "b", "c"], [("a", "b"), ("b", "a"), ("b", "c")])
    assert pos["a"][0] == pos["b"][0] < pos["c"][0]


def test_node_table_from_saved_graph(graph_bundle):
    table = node_table(graph_bundle.graph).set_index("path")
    assert table.loc["app/utils.py", "fan_in"] == 3  # models, billing, main
    assert table.loc["main.py", "fan_in"] == 0 and table.loc["main.py", "fan_out"] == 3
    cycle_members = set(table.index[table["in_cycle"]])
    assert cycle_members == {"app/models.py", "app/utils.py"}
    assert len(table) == 6
