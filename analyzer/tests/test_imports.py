from __future__ import annotations

import ast

from codescope_analyzer.analyzers.imports import analyze_imports


def _run(src: str, path: str = "m.py"):
    return analyze_imports(path, ast.parse(src))


def _unused(src: str, path: str = "m.py") -> list[tuple[int, int, str]]:
    return [(f.line, f.column, f.data["bound_name"]) for f in _run(src, path).findings
            if f.rule == "CS-IMP001" and f.severity.value != "info"]


def test_sample_repository_known_unused_imports(messy_result) -> None:
    found = {(f.line, f.data["bound_name"]) for f in messy_result.findings
             if f.path == "import_cases.py" and f.rule == "CS-IMP001"}
    assert found == {(2, "os"), (4, "j"), (5, "os"), (6, "collections"), (7, "Optional")}
    metric = next(m for m in messy_result.files if m.path == "import_cases.py")
    assert metric.import_count == 9 and metric.unused_imports == 5


def test_aliases_bind_the_alias_not_the_module() -> None:
    assert _unused("import numpy as np\nnumpy.array\n") == [(1, 8, "np")]
    assert _unused("import numpy as np\nnp.array\n") == []
    assert _unused("from a import b as c\nb\n") == [(1, 15, "c")]
    assert _unused("from a import b as c\nc()\n") == []


def test_dotted_import_binds_root_name() -> None:
    assert _unused("import os.path\nos.getcwd()\n") == []
    assert _unused("import os.path\npath = 1\n") == [(1, 8, "os")]


def test_each_alias_has_its_own_location() -> None:
    src = "from m import (\n    a,\n    b,\n)\nb()\n"
    assert _unused(src) == [(2, 5, "a")]


def test_usage_forms_count_as_use() -> None:
    assert _unused("import a\nx: 'a.Thing' = 1\n") == []
    assert _unused("from t import Foo\ndef f(x: 'Foo') -> None: ...\n") == []
    assert _unused("from t import List, Foo\ny: List['Foo'] = []\n") == []
    assert _unused("import a\n@a.deco\ndef f(): ...\n") == []
    assert _unused("import a\nprint(f'{a.x}')\n") == []
    assert _unused("import a\n__all__ = ['a']\n") == []
    assert _unused("import a\n__all__ = []\n__all__ += ['a']\n") == []


def test_redundant_alias_is_explicit_reexport() -> None:
    assert _unused("import os as os\nfrom m import x as x\n") == []


def test_assignment_is_not_use() -> None:
    assert _unused("import a\na = 1\n") == [(1, 8, "a")]


def test_function_scope_imports_are_scope_aware() -> None:
    src = "def f():\n    import q\n    return 1\ndef g():\n    import q\n    return q.x\n"
    assert _unused(src) == [(2, 12, "q")]


def test_future_imports_never_reported() -> None:
    assert _unused("from __future__ import annotations\n") == []


def test_wildcard_gets_its_own_rule_and_is_not_counted_unused() -> None:
    result = _run("from m import *\n")
    assert [f.rule for f in result.findings] == ["CS-IMP002"]
    assert result.unused == 0


def test_init_module_unused_import_is_info_reexport() -> None:
    result = _run("from .a import b\n", path="pkg/__init__.py")
    (finding,) = result.findings
    assert finding.severity.value == "info" and "re-export" in finding.message
    assert result.unused == 0


def test_findings_carry_required_fields(messy_result) -> None:
    for f in messy_result.findings:
        assert f.path and f.rule and f.message and f.severity
