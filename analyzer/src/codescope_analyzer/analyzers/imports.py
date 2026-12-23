"""Unused-import detector for Python, built on the standard-library AST.

What counts as a *use* of an imported name:

* any `Name` load/delete of the bound name inside the import's scope (the module for top-level
  imports, the enclosing function/class for local imports) - attribute chains such as
  `os.path.join` use the root name `os`;
* a name inside a string annotation (`x: "Foo"`, `-> "Foo"`, `List["Foo"]`);
* a string entry of a module-level `__all__` list/tuple (assignment, `+=`, or `.extend/.append`
  with literal strings).

Binding rules: `import a.b.c` binds `a`; `import a.b as c` binds `c`; `from m import n as k` binds
`k`. `from __future__ import ...` is never reported. `import x as x` and `from m import y as y`
are treated as explicit re-exports (PEP 484), and in `__init__.py` an otherwise unused import is
reported as `info` because it is probably a re-export. Wildcard imports cannot be verified and
get their own informational rule.

The detector is conservative by design: it does not evaluate code, so a name referenced only
through `eval`, `getattr` on a module, or free-form strings is invisible to it.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from dataclasses import dataclass

from codescope_analyzer.models import Category, Finding, Severity
from codescope_analyzer.rules import CS_UNUSED_IMPORT, CS_WILDCARD_IMPORT, RULES

TOOL = "codescope/ast"
_ScopeNode = ast.Module | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


@dataclass(frozen=True, slots=True)
class ImportRecord:
    bound_name: str
    display: str  # what was written, e.g. "os.path as p" or "from json import loads"
    line: int
    column: int
    end_line: int | None
    scope: _ScopeNode
    explicit_reexport: bool
    wildcard: bool


@dataclass(slots=True)
class ImportsResult:
    total_imports: int
    unused: int  # excludes wildcard and probable re-exports in __init__.py
    findings: list[Finding]


_BLOCK_FIELDS = frozenset(("body", "orelse", "finalbody", "handlers", "cases"))


def child_statements(node: ast.AST) -> Iterator[ast.AST]:
    """Direct child statements (and except/match blocks) only. Imports and definitions can only occur in
    statement position, so skipping expression nodes makes the traversal several times cheaper."""
    for field in node._fields:  # field order == source order (e.g. Try: body, handlers, orelse, finalbody)
        if field in _BLOCK_FIELDS:
            children = getattr(node, field, None)
            if isinstance(children, list):
                yield from children


def _collect_imports(tree: ast.Module) -> list[ImportRecord]:
    records: list[ImportRecord] = []

    def visit(node: ast.AST, scope: _ScopeNode) -> None:
        for child in child_statements(node):
            if isinstance(child, ast.Import):
                for alias in child.names:
                    root = alias.name.split(".")[0]
                    bound = alias.asname or root
                    shown = alias.name + (f" as {alias.asname}" if alias.asname else "")
                    records.append(
                        ImportRecord(
                            bound, f"import {shown}", alias.lineno, alias.col_offset + 1,
                            alias.end_lineno, scope,
                            explicit_reexport=alias.asname is not None and alias.asname == alias.name,
                            wildcard=False,
                        )
                    )
            elif isinstance(child, ast.ImportFrom):
                module = "." * child.level + (child.module or "")
                if child.module == "__future__" and child.level == 0:
                    continue
                for alias in child.names:
                    if alias.name == "*":
                        records.append(
                            ImportRecord("*", f"from {module} import *", child.lineno,
                                         child.col_offset + 1, child.end_lineno, scope, False, True)
                        )
                        continue
                    bound = alias.asname or alias.name
                    shown = alias.name + (f" as {alias.asname}" if alias.asname else "")
                    records.append(
                        ImportRecord(
                            bound, f"from {module} import {shown}", alias.lineno,
                            alias.col_offset + 1, alias.end_lineno, scope,
                            explicit_reexport=alias.asname is not None and alias.asname == alias.name,
                            wildcard=False,
                        )
                    )
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                visit(child, child)
            else:
                visit(child, scope)

    visit(tree, tree)
    return records


def _names_in_string_annotation(text: str) -> set[str]:
    try:
        parsed = ast.parse(text.strip(), mode="eval")
    except (SyntaxError, ValueError, RecursionError):
        return set()
    return {n.id for n in ast.walk(parsed) if isinstance(n, ast.Name)}


def _used_names(scope: ast.AST) -> set[str]:
    """Names loaded (or deleted) inside `scope`, including names in string annotations. One walk."""
    used: set[str] = set()
    annotations: list[ast.expr] = []
    for node in ast.walk(scope):
        if isinstance(node, ast.Name):
            if isinstance(node.ctx, (ast.Load, ast.Del)):
                used.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.returns is not None:
                annotations.append(node.returns)
            args = node.args
            for arg in (*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg):
                if arg is not None and arg.annotation is not None:
                    annotations.append(arg.annotation)
        elif isinstance(node, ast.AnnAssign):
            annotations.append(node.annotation)
    for annotation in annotations:
        for sub in ast.walk(annotation):
            if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                used |= _names_in_string_annotation(sub.value)
    return used


def _dunder_all(tree: ast.Module) -> set[str]:
    names: set[str] = set()

    def strings(value: ast.AST) -> set[str]:
        if isinstance(value, (ast.List, ast.Tuple, ast.Set)):
            return {
                e.value for e in value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)
            }
        return set()

    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets
        ):
            names |= strings(node.value)
        elif (
            isinstance(node, ast.AugAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "__all__"
        ):
            names |= strings(node.value)
        elif isinstance(node, ast.AnnAssign) and (
            isinstance(node.target, ast.Name) and node.target.id == "__all__" and node.value
        ):
            names |= strings(node.value)
        elif (
            isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Attribute)
            and isinstance(node.value.func.value, ast.Name)
            and node.value.func.value.id == "__all__"
            and node.value.func.attr in ("extend", "append")
        ):
            for arg in node.value.args:
                names |= strings(arg)
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    names.add(arg.value)
    return names


def analyze_imports(path: str, tree: ast.Module) -> ImportsResult:
    records = _collect_imports(tree)
    if not records:
        return ImportsResult(0, 0, [])

    is_init = path.rsplit("/", 1)[-1] == "__init__.py"
    exported = _dunder_all(tree)
    scope_cache: dict[int, set[str]] = {}

    def used_in(scope: ast.AST) -> set[str]:
        key = id(scope)
        if key not in scope_cache:
            scope_cache[key] = _used_names(scope)
        return scope_cache[key]

    findings: list[Finding] = []
    unused = 0
    for rec in records:
        if rec.wildcard:
            findings.append(
                Finding(
                    rule=CS_WILDCARD_IMPORT,
                    severity=Severity.INFO,
                    category=Category.IMPORTS,
                    tool=TOOL,
                    path=path,
                    line=rec.line,
                    end_line=rec.end_line,
                    column=rec.column,
                    title=RULES[CS_WILDCARD_IMPORT].title,
                    message=(
                        f"`{rec.display}` makes it impossible to verify which imported names "
                        "are used."
                    ),
                    suggestion=RULES[CS_WILDCARD_IMPORT].suggestion,
                    data={"import": rec.display},
                )
            )
            continue
        if rec.explicit_reexport or rec.bound_name in exported:
            continue
        if rec.bound_name in used_in(rec.scope):
            continue
        probable_reexport = is_init and isinstance(rec.scope, ast.Module)
        severity = Severity.INFO if probable_reexport else Severity.WARNING
        if not probable_reexport:
            unused += 1
        message = f"`{rec.display}` is imported but never used (bound name `{rec.bound_name}`)."
        if probable_reexport:
            message += " In an `__init__.py` this is often an intentional re-export."
        findings.append(
            Finding(
                rule=CS_UNUSED_IMPORT,
                severity=severity,
                category=Category.IMPORTS,
                tool=TOOL,
                path=path,
                line=rec.line,
                end_line=rec.end_line,
                column=rec.column,
                title=RULES[CS_UNUSED_IMPORT].title,
                message=message,
                suggestion=RULES[CS_UNUSED_IMPORT].suggestion,
                data={"import": rec.display, "bound_name": rec.bound_name,
                      "probable_reexport": probable_reexport},
            )
        )
    return ImportsResult(len(records), unused, findings)
