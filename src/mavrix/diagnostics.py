"""Error and warning objects, plus a pretty renderer with a caret under the problem."""

from __future__ import annotations

import os
import sys
from typing import List, Optional, Sequence


class MavrixError(Exception):
    """One problem in Mavrix source code (a syntax error, a bad name, ...)."""

    def __init__(
        self,
        message: str,
        line: int = 0,
        col: int = 0,
        end_col: Optional[int] = None,
        hint: Optional[str] = None,
        severity: str = "error",
        incomplete: bool = False,
    ):
        super().__init__(message)
        self.message = message
        self.line = line  # 1-based, 0 = unknown
        self.col = col  # 0-based
        self.end_col = end_col if end_col is not None else col + 1
        self.hint = hint
        self.severity = severity
        self.incomplete = incomplete  # "ran out of input" - the REPL asks for more lines

    def __str__(self) -> str:
        where = f" (line {self.line})" if self.line else ""
        return f"{self.message}{where}"


class CompileError(Exception):
    """Raised when a program has one or more errors."""

    def __init__(self, diagnostics: Sequence[MavrixError]):
        self.diagnostics: List[MavrixError] = list(diagnostics)
        super().__init__(str(self.diagnostics[0]) if self.diagnostics else "compile error")

    @property
    def incomplete(self) -> bool:
        return bool(self.diagnostics) and all(d.incomplete for d in self.diagnostics)

    def render(self, source: str, filename: str = "<string>", color: Optional[bool] = None) -> str:
        return "\n\n".join(render(d, source, filename, color) for d in self.diagnostics)


def use_color(stream=None) -> bool:
    stream = stream or sys.stderr
    if os.environ.get("NO_COLOR"):
        return False
    return hasattr(stream, "isatty") and stream.isatty()


def _paint(text: str, code: str, on: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if on else text


def render(diag: MavrixError, source: str, filename: str = "<string>", color: Optional[bool] = None) -> str:
    """Format a diagnostic like this::

        error: Expected 'then' after the condition
          --> demo.mvx:2:21
           |
         2 | if age is at least 18
           |                      ^
           = hint: Add the word 'then'.
    """
    on = use_color() if color is None else color
    red = "1;31" if diag.severity == "error" else "1;33"
    lines = source.splitlines()
    out = [f"{_paint(diag.severity, red, on)}: {_paint(diag.message, '1', on)}"]
    if diag.line:
        width = len(str(diag.line))
        pad = " " * width
        out.append(f"{pad}{_paint('-->', '1;34', on)} {filename}:{diag.line}:{diag.col + 1}")
        out.append(f"{pad} {_paint('|', '1;34', on)}")
        text = lines[diag.line - 1] if 0 < diag.line <= len(lines) else ""
        out.append(f"{_paint(str(diag.line), '1;34', on)} {_paint('|', '1;34', on)} {text}")
        length = max(1, min(diag.end_col, max(len(text), diag.col + 1)) - diag.col)
        out.append(f"{pad} {_paint('|', '1;34', on)} {' ' * diag.col}{_paint('^' * length, red, on)}")
    if diag.hint:
        pad = " " * (len(str(diag.line)) if diag.line else 1)
        out.append(f"{pad} {_paint('=', '1;34', on)} {_paint('hint:', '1;32', on)} {diag.hint}")
    return "\n".join(out)
