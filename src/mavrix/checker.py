"""Semantic checks that run after parsing: unknown names and risky names."""

from __future__ import annotations

import ast
import builtins
import difflib
from typing import List, Set

from .diagnostics import MavrixError
from .parser import STATEMENT_WORDS

_MODULE_NAMES = {"__name__", "__file__", "__doc__", "__builtins__", "__package__", "__spec__", "__loader__"}
_SHADOW_WARN = {
    "print", "input", "len", "list", "dict", "set", "str", "int", "float", "bool", "tuple", "range", "sum",
    "min", "max", "abs", "round", "sorted", "reversed", "type", "id", "map", "filter", "zip", "open", "next",
    "iter", "any", "all", "format", "hash", "object", "enumerate", "chr", "ord", "pow", "divmod", "repr",
}
_BUILTINS = set(dir(builtins)) | _MODULE_NAMES


def _bound_names(tree: ast.AST) -> Set[str]:
    names: Set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            names.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, ast.arg):
            names.add(n.arg)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            names.add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                names.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            names.update(n.names)
    return names


def check(tree: ast.Module, known_names=()) -> List[MavrixError]:
    """Return a list of diagnostics (errors and warnings) for a parsed program."""
    problems: List[MavrixError] = []
    star = any(isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names) for n in ast.walk(tree))
    bound = _bound_names(tree)
    known = bound | _BUILTINS | set(known_names)
    reported: Set[str] = set()

    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and not star:
            if n.id in known or n.id in reported:
                continue
            reported.add(n.id)
            hint = None
            if n.id in STATEMENT_WORDS:
                hint = f"'{n.id}' is a command - it must be at the start of a line."
            elif n.id in ("null", "none", "nil", "undefined"):
                hint = "Use 'nothing' for 'no value'."
            elif n.id in ("True", "False", "None"):
                hint = "Use lowercase: true, false, nothing."
            else:
                close = difflib.get_close_matches(n.id, sorted(known), n=1, cutoff=0.7)
                hint = f"Did you mean '{close[0]}'?" if close else "Give it a value first, e.g.: set " + n.id + " = 0"
            problems.append(MavrixError(
                f"The name '{n.id}' is not defined", n.lineno, n.col_offset, n.col_offset + len(n.id), hint,
            ))
        # shadowing warnings
        names = []
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            names = [(n.id, n)]
        elif isinstance(n, ast.FunctionDef):
            names = [(n.name, n)]
        elif isinstance(n, ast.arg):
            names = [(n.arg, n)]
        for name, node in names:
            if name in _SHADOW_WARN:
                problems.append(MavrixError(
                    f"The name '{name}' hides Python's built-in '{name}'", node.lineno, node.col_offset,
                    node.col_offset + len(name), f"Use a different name, or '{name}(...)' will stop working later.",
                    severity="warning",
                ))
    problems.sort(key=lambda d: (d.line, d.col))
    return problems
