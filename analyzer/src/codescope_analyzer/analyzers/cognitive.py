"""Cognitive complexity and nesting depth for Python functions, computed from the AST.

Modelled on SonarSource's "Cognitive Complexity" whitepaper (G. Ann Campbell). Rules used here:

* +1, plus the current nesting level, for: `if`, `for`, `async for`, `while`, `except`,
  `match`, and conditional expressions (`a if c else b`).
* +1 (no nesting penalty) for each `elif` and each `else` that belongs to `if`, `for`, `while`.
* +1 for each *sequence* of identical boolean operators (`a and b and c` is one; `a and b or c`
  is two).
* +1 once if the function calls itself by name (direct recursion).
* Nesting level rises inside the bodies of the structures above and inside lambdas.
* Comprehensions are not counted. Nested `def`s are *not* folded into the parent: they are
  scored as functions of their own (a deliberate simplification, so totals are not double counted).

The result is deterministic and depends only on the syntax tree.
"""

from __future__ import annotations

import ast

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef


class _Visitor:
    def __init__(self, func: FunctionNode, owner_class: str | None) -> None:
        self.func = func
        self.owner_class = owner_class
        self.score = 0
        self.max_nesting = 0
        self.recursive = False

    # -- helpers ---------------------------------------------------------------------
    def _structure(self, nesting: int, *, nested: bool = True) -> None:
        self.score += 1 + (nesting if nested else 0)

    def _body(self, stmts: list[ast.stmt], nesting: int) -> None:
        self.max_nesting = max(self.max_nesting, nesting)
        for stmt in stmts:
            self.stmt(stmt, nesting)

    # -- statements ------------------------------------------------------------------
    def stmt(self, node: ast.stmt, nesting: int) -> None:
        if isinstance(node, ast.If):
            self._structure(nesting)
            self.expr(node.test, nesting)
            self._body(node.body, nesting + 1)
            self._orelse(node.orelse, nesting)
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            self._structure(nesting)
            self.expr(node.iter, nesting)
            self._body(node.body, nesting + 1)
            if node.orelse:
                self.score += 1
                self._body(node.orelse, nesting + 1)
        elif isinstance(node, ast.While):
            self._structure(nesting)
            self.expr(node.test, nesting)
            self._body(node.body, nesting + 1)
            if node.orelse:
                self.score += 1
                self._body(node.orelse, nesting + 1)
        elif isinstance(node, (ast.Try, ast.TryStar)):
            self._body(node.body, nesting)
            for handler in node.handlers:
                self._structure(nesting)
                if handler.type is not None:
                    self.expr(handler.type, nesting)
                self._body(handler.body, nesting + 1)
            self._body(node.orelse, nesting)
            self._body(node.finalbody, nesting)
        elif isinstance(node, ast.Match):
            self._structure(nesting)
            self.expr(node.subject, nesting)
            for case in node.cases:
                if case.guard is not None:
                    self.expr(case.guard, nesting + 1)
                self._body(case.body, nesting + 1)
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                self.expr(item.context_expr, nesting)
            self._body(node.body, nesting)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return  # nested definitions are scored separately
        else:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.expr):
                    self.expr(child, nesting)
                elif isinstance(child, ast.stmt):
                    self.stmt(child, nesting)

    def _orelse(self, orelse: list[ast.stmt], nesting: int) -> None:
        if not orelse:
            return
        if len(orelse) == 1 and isinstance(orelse[0], ast.If):
            elif_node = orelse[0]
            self.score += 1  # elif: no nesting penalty
            self.expr(elif_node.test, nesting)
            self._body(elif_node.body, nesting + 1)
            self._orelse(elif_node.orelse, nesting)
        else:
            self.score += 1  # else
            self._body(orelse, nesting + 1)

    # -- expressions -----------------------------------------------------------------
    def expr(self, node: ast.expr, nesting: int, parent_bool: type[ast.boolop] | None = None) -> None:
        if isinstance(node, ast.BoolOp):
            if parent_bool is not type(node.op):
                self.score += 1
            for value in node.values:
                self.expr(value, nesting, type(node.op))
            return
        if isinstance(node, ast.IfExp):
            self._structure(nesting)
            self.max_nesting = max(self.max_nesting, nesting + 1)
            self.expr(node.test, nesting)
            self.expr(node.body, nesting + 1)
            self.expr(node.orelse, nesting + 1)
            return
        if isinstance(node, ast.Lambda):
            self.max_nesting = max(self.max_nesting, nesting + 1)
            self.expr(node.body, nesting + 1)
            return
        if isinstance(node, ast.Call):
            self._check_recursion(node)
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.expr):
                self.expr(child, nesting)
            elif isinstance(child, (ast.comprehension, ast.keyword)):
                for grand in ast.iter_child_nodes(child):
                    if isinstance(grand, ast.expr):
                        self.expr(grand, nesting)

    def _check_recursion(self, call: ast.Call) -> None:
        target = call.func
        if isinstance(target, ast.Name) and target.id == self.func.name and self.owner_class is None:
            self.recursive = True
        elif (
            isinstance(target, ast.Attribute)
            and isinstance(target.value, ast.Name)
            and target.value.id in ("self", "cls")
            and target.attr == self.func.name
            and self.owner_class is not None
        ):
            self.recursive = True


def cognitive_complexity(func: FunctionNode, owner_class: str | None = None) -> tuple[int, int]:
    """Return `(cognitive_complexity, max_nesting_depth)` for one function."""
    visitor = _Visitor(func, owner_class)
    visitor._body(func.body, 0)
    if visitor.recursive:
        visitor.score += 1
    return visitor.score, visitor.max_nesting
