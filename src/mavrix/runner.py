"""Run Mavrix programs and explain runtime errors in terms of the .mvx source."""

from __future__ import annotations

import os
import re
import sys
import traceback
from typing import Dict, List, Optional

from . import importer
from .compiler import compile_source
from .diagnostics import CompileError, MavrixError, render, use_color

_HINTS = [
    (ZeroDivisionError, None, "You can't divide by zero. Check the number you are dividing by."),
    (UnboundLocalError, None, "A variable inside a function was used before it got a value. To change an outer variable, add: global name"),
    (NameError, None, "This name has no value yet. Did you forget 'set', or misspell it?"),
    (TypeError, r"can only concatenate str", 'You are adding text and a number. Convert first: say "Age: " + str(age)'),
    (TypeError, r"unsupported operand", "These two values cannot be combined with that operator (for example text and a number)."),
    (TypeError, r"not callable", "You are using a value like a function. Check for a missing operator or a name used twice."),
    (TypeError, r"positional argument", "The number of inputs given does not match the function's 'define' line."),
    (ValueError, r"invalid literal", "That text is not a number. 'ask number' only accepts digits."),
    (ValueError, None, "The value has the right type but the wrong content."),
    (IndexError, None, "That position is not in the list. Positions start at 0 and stop at length - 1."),
    (KeyError, None, "That key is not in the dictionary."),
    (AttributeError, None, "This value does not have that property or function. Check the spelling."),
    (ModuleNotFoundError, None, "That module is not installed or is misspelled."),
    (EOFError, None, "The program asked for input, but there was none (input ended)."),
    (RecursionError, None, "A function keeps calling itself without stopping. Add a case that ends the recursion."),
    (FileNotFoundError, None, "That file does not exist. Check the name and the folder."),
]


def hint_for(exc: BaseException) -> Optional[str]:
    for kind, pattern, text in _HINTS:
        if isinstance(exc, kind) and (pattern is None or re.search(pattern, str(exc))):
            return text
    return None


def report_exception(exc: BaseException, sources: Dict[str, str], debug: bool = False, stream=None) -> None:
    """Print a friendly report for an error raised by a running Mavrix program."""
    stream = stream or sys.stderr
    color = use_color(stream)
    frame = None
    for fr in traceback.extract_tb(exc.__traceback__):
        if fr.filename in sources or fr.filename.endswith(".mvx"):
            frame = fr
    title = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
    if frame is not None:
        src = sources.get(frame.filename)
        if src is None:
            try:
                with open(frame.filename, encoding="utf-8") as fh:
                    src = fh.read()
            except OSError:
                src = ""
        text = src.splitlines()[frame.lineno - 1] if src and 0 < frame.lineno <= len(src.splitlines()) else ""
        col = getattr(frame, "colno", None) or (len(text) - len(text.lstrip()))
        end = getattr(frame, "end_colno", None) or len(text)
        if getattr(frame, "end_lineno", frame.lineno) != frame.lineno:
            end = len(text)
        diag = MavrixError(title, frame.lineno, col, max(end, col + 1), hint_for(exc))
        print(render(diag, src, frame.filename, color), file=stream)
    else:
        print(f"error: {title}", file=stream)
        h = hint_for(exc)
        if h:
            print(f"  = hint: {h}", file=stream)
    if debug:
        print("\nPython traceback:", file=stream)
        traceback.print_exception(type(exc), exc, exc.__traceback__, file=stream)


def execute(source: str, filename: str = "<string>", *, debug: bool = False, warnings: bool = True,
            argv: Optional[List[str]] = None) -> int:
    """Compile and run ``source``. Returns a process exit code."""
    try:
        comp = compile_source(source, filename)
    except CompileError as err:
        print(err.render(source, filename), file=sys.stderr)
        return 1
    if warnings:
        for w in comp.warnings:
            print(render(w, source, filename), file=sys.stderr)
    importer.install()
    folder = os.path.dirname(os.path.abspath(filename)) if os.path.exists(filename) else os.getcwd()
    sys.path.insert(0, folder)
    old_argv = sys.argv
    sys.argv = argv or [filename]
    scope = {"__name__": "__main__", "__file__": filename}
    try:
        exec(comp.code(), scope)
    except SystemExit as stop:
        return stop.code if isinstance(stop.code, int) else (0 if stop.code is None else 1)
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130
    except Exception as exc:  # noqa: BLE001 - user code may raise anything
        report_exception(exc, {filename: source}, debug)
        return 1
    finally:
        sys.argv = old_argv
        if sys.path and sys.path[0] == folder:
            sys.path.pop(0)
    return 0
