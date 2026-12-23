"""Python import graph: which repository file imports which other repository file.

Only edges that can be resolved to a file *inside the analysed repository* become graph edges.
Everything else is counted separately as an external module (standard library or third party)
or as unresolved, never guessed. Scope and limits:

* Python only. JavaScript/TypeScript imports are not resolved.
* Module names come from the directory layout: a file's dotted name starts at its topmost
  directory chain that contains `__init__.py`; a file outside any package is named by its stem.
  Namespace packages (directories without `__init__.py`) are therefore not resolved, and if two
  files claim the same dotted name the name is treated as ambiguous and not resolved.
* Imports inside functions, `try` blocks and `if TYPE_CHECKING` blocks are included.
* Dynamic imports (`importlib`, `__import__`) are not seen.
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Iterator

from codescope_analyzer.analyzers.imports import child_statements
from codescope_analyzer.models import ImportEdge, ImportGraph

_STDLIB = frozenset(sys.stdlib_module_names)


def _module_names(paths: list[str]) -> tuple[dict[str, str], dict[str, str]]:
    """Return (dotted name -> path, path -> dotted package of the file)."""
    path_set = set(paths)
    by_name: dict[str, list[str]] = {}
    package_of: dict[str, str] = {}
    for path in paths:
        parts = path.split("/")
        stem = parts[-1][:-3] if parts[-1].endswith(".py") else parts[-1]
        directories = parts[:-1]
        # walk up while the directory is a package
        package: list[str] = []
        for depth in range(len(directories), 0, -1):
            if "/".join([*directories[:depth], "__init__.py"]) in path_set:
                package.insert(0, directories[depth - 1])
            else:
                break
        if stem == "__init__":
            dotted = ".".join(package)
            package_of[path] = dotted
        else:
            dotted = ".".join([*package, stem])
            package_of[path] = ".".join(package)
        if dotted:
            by_name.setdefault(dotted, []).append(path)
    unique = {name: files[0] for name, files in by_name.items() if len(files) == 1}
    return unique, package_of


def _resolve(name: str, by_name: dict[str, str]) -> str | None:
    """Longest dotted prefix of `name` that is a repository module."""
    pieces = name.split(".")
    for end in range(len(pieces), 0, -1):
        hit = by_name.get(".".join(pieces[:end]))
        if hit is not None:
            return hit
    return None


def build_import_graph(trees: dict[str, ast.Module]) -> ImportGraph:
    by_name, package_of = _module_names(sorted(trees))
    edges: dict[tuple[str, str], ImportEdge] = {}
    external: dict[str, int] = {}
    stdlib: set[str] = set()
    unresolved = 0

    def add_edge(src: str, dst: str, line: int) -> None:
        if src == dst:
            return
        key = (src, dst)
        if key in edges:
            edges[key].count += 1
        else:
            edges[key] = ImportEdge(src, dst, line, 1)

    def add_external(top: str) -> None:
        external[top] = external.get(top, 0) + 1
        if top in _STDLIB:
            stdlib.add(top)

    def statements(tree: ast.AST) -> Iterator[ast.AST]:
        stack = [tree]
        while stack:
            node = stack.pop()
            yield node
            stack.extend(reversed(list(child_statements(node))))

    for src, tree in trees.items():
        for node in statements(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    target = _resolve(alias.name, by_name)
                    if target is not None:
                        add_edge(src, target, node.lineno)
                    else:
                        add_external(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    package = package_of.get(src, "")
                    base = package.split(".") if package else []
                    keep = len(base) - (node.level - 1)
                    if keep < 0:
                        unresolved += 1
                        continue
                    module = ".".join([*base[:keep], *([node.module] if node.module else [])])
                    relative = True
                else:
                    module = node.module or ""
                    relative = False
                resolved_any = False
                target = by_name.get(module) if module else None
                if target is not None:
                    add_edge(src, target, node.lineno)
                    resolved_any = True
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    sub = by_name.get(f"{module}.{alias.name}" if module else alias.name)
                    if sub is not None:
                        add_edge(src, sub, node.lineno)
                        resolved_any = True
                if not resolved_any:
                    if relative:
                        unresolved += 1
                    elif module:
                        add_external(module.split(".")[0])
    ordered = sorted(edges.values(), key=lambda e: (e.source, e.target))
    return ImportGraph(
        edges=ordered,
        nodes=sorted(trees),
        external_modules=dict(sorted(external.items(), key=lambda kv: (-kv[1], kv[0]))),
        stdlib_modules=sorted(stdlib),
        unresolved_relative=unresolved,
        python_files=len(trees),
    )
