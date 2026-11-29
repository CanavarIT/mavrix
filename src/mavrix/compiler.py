"""Public compile API: source text -> Python AST / Python source / code object."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import List

from .checker import check
from .diagnostics import CompileError, MavrixError
from .parser import parse


@dataclass
class Compilation:
    source: str
    filename: str
    module: ast.Module
    warnings: List[MavrixError] = field(default_factory=list)

    def python(self) -> str:
        """The generated, human-readable Python source."""
        ast.fix_missing_locations(self.module)
        return ast.unparse(self.module) + "\n"

    def code(self, mode: str = "exec"):
        """A runnable code object whose line numbers are Mavrix line numbers."""
        ast.fix_missing_locations(self.module)
        return compile(self.module, self.filename, mode)


def compile_source(source: str, filename: str = "<string>", known_names=()) -> Compilation:
    """Parse and check ``source``. Raises :class:`CompileError` on errors."""
    module = parse(source)
    problems = check(module, known_names)
    errors = [p for p in problems if p.severity == "error"]
    if errors:
        raise CompileError(errors + [p for p in problems if p.severity != "error"])
    return Compilation(source, filename, module, [p for p in problems if p.severity != "error"])


def transpile(source: str, filename: str = "<string>") -> str:
    """Convenience: Mavrix source in, Python source out."""
    return compile_source(source, filename).python()
