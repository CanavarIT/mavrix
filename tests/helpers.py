import contextlib
import io

from mavrix import CompileError, transpile
from mavrix.runner import execute


def py(src: str) -> str:
    """Mavrix -> Python text (stripped)."""
    return transpile(src).strip()


def run(src: str, stdin: str = ""):
    """Run a program, return (exit_code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    import sys
    old_in = sys.stdin
    sys.stdin = io.StringIO(stdin)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = execute(src, "test.mvx")
    finally:
        sys.stdin = old_in
    return code, out.getvalue(), err.getvalue()


def errors(src: str):
    """Return the list of diagnostics raised for bad source."""
    try:
        transpile(src)
    except CompileError as e:
        return e.diagnostics
    raise AssertionError("expected a CompileError")
