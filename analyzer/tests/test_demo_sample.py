"""The shipped sample repository (`samples/demo-shop`) must produce exactly the documented results."""

from __future__ import annotations

import importlib.util
import zipfile
from pathlib import Path

import pytest
from conftest import needs_eslint, needs_ruff

from codescope_analyzer import analyze_directory

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "samples" / "demo-shop"


@pytest.fixture(scope="module")
def result():
    return analyze_directory(DEMO)


def _by_rule(result, rule):
    return sorted((f.path, f.line) for f in result.findings if f.rule == rule)


def test_complexity(result):
    fn = next(f for f in result.functions if f.qualname == "shipping_cost")
    assert (fn.cyclomatic, fn.cognitive, fn.line) == (11, 11, 6)
    assert _by_rule(result, "CS-CX001") == [("shop/pricing.py", 6)]
    assert len(result.functions) == 6


def test_unused_imports(result):
    assert _by_rule(result, "CS-IMP001") == [("shop/pricing.py", 1), ("shop/pricing.py", 2), ("shop/pricing.py", 3)]
    assert not any("List" in f.message for f in result.findings if f.rule == "CS-IMP001")


def test_duplicate_block_is_textual(result):
    dup = [f for f in result.findings if f.rule == "CS-DUP001"]
    assert len(dup) == 1 and dup[0].path == "shop/invoices.py" and dup[0].line == 1
    assert {loc["path"] for loc in dup[0].data["locations"]} == {"shop/invoices.py", "shop/orders.py"}
    assert dup[0].data["semantic_equivalence"] == "not_assessed"


@needs_ruff
def test_ruff_finding(result):
    assert _by_rule(result, "ruff:E722") == [("shop/invoices.py", 15)]


@needs_eslint
def test_eslint_findings(result):
    assert _by_rule(result, "eslint:no-var") == [("web/cart.js", 2), ("web/cart.js", 3)]
    assert _by_rule(result, "eslint:eqeqeq") == [("web/cart.js", 4)]


def test_import_graph(result):
    edges = {(e.source, e.target) for e in result.import_graph.edges}
    assert edges == {("shop/orders.py", "shop/pricing.py")}


def test_demo_zip_matches_the_folder():
    with zipfile.ZipFile(ROOT / "samples" / "demo-shop.zip") as zf:
        packed = {n.removeprefix("demo-shop/"): zf.read(n) for n in zf.namelist()}
    on_disk = {p.relative_to(DEMO).as_posix(): p.read_bytes() for p in DEMO.rglob("*") if p.is_file()}
    assert packed == on_disk, "samples/demo-shop.zip is stale: run python samples/build_demo_zip.py"


def test_sample_is_never_part_of_the_package_import_path():
    assert importlib.util.find_spec("shop") is None
