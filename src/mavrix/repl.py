"""Interactive prompt: type Mavrix, see results immediately."""

from __future__ import annotations

import ast
import sys
from typing import List

from . import __version__, importer
from .compiler import compile_source
from .diagnostics import CompileError, render
from .runner import report_exception

HELP = """Commands:  :help  show this     :py  show/hide the generated Python     :exit  leave (or Ctrl-D)
Blocks (if, repeat, define ...) continue on the next line until you type 'end'."""


def _is_print(stmt: ast.stmt) -> bool:
    return (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)
            and isinstance(stmt.value.func, ast.Name) and stmt.value.func.id == "print")


def run_source(src: str, scope: dict, show_python: bool = False) -> bool:
    """Compile and run one REPL entry. Returns False when more input is needed."""
    try:
        comp = compile_source(src, "<repl>", known_names=set(scope))
    except CompileError as err:
        if err.incomplete:
            return False
        print(err.render(src, "<repl>"), file=sys.stderr)
        return True
    for w in comp.warnings:
        print(render(w, src, "<repl>"), file=sys.stderr)
    if show_python:
        print("\n".join("  | " + ln for ln in comp.python().splitlines()))
    body = comp.module.body
    last_value = None
    if body and isinstance(body[-1], ast.Expr) and not _is_print(body[-1]):
        last_value = ast.Expression(body=body.pop().value)
    try:
        if body:
            exec(compile(ast.Module(body=body, type_ignores=[]), "<repl>", "exec"), scope)
        if last_value is not None:
            ast.fix_missing_locations(last_value)
            result = eval(compile(last_value, "<repl>", "eval"), scope)
            if result is not None:
                print(repr(result))
    except Exception as exc:  # noqa: BLE001
        report_exception(exc, {"<repl>": src})
    return True


def repl() -> int:
    try:
        import readline  # noqa: F401  (enables arrow keys / history)
    except ImportError:
        pass
    importer.install()
    print(f"Mavrix {__version__} - type :help for help, :exit to leave.")
    scope = {"__name__": "__main__"}
    buffer: List[str] = []
    show_python = False
    while True:
        try:
            line = input("... " if buffer else ">>> ")
        except EOFError:
            print()
            return 0
        except KeyboardInterrupt:
            print("\n(cancelled)")
            buffer = []
            continue
        cmd = line.strip()
        if not buffer and cmd in (":exit", ":quit", "exit", "quit"):
            return 0
        if not buffer and cmd == ":help":
            print(HELP)
            continue
        if not buffer and cmd == ":py":
            show_python = not show_python
            print(f"Showing generated Python: {'on' if show_python else 'off'}")
            continue
        if not buffer and not cmd:
            continue
        buffer.append(line)
        if run_source("\n".join(buffer), scope, show_python):
            buffer = []
