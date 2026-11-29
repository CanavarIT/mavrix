"""Mavrix - a small, readable language that transpiles to Python."""

__version__ = "0.3.0"

from .compiler import Compilation, compile_source, transpile  # noqa: E402
from .diagnostics import CompileError, MavrixError  # noqa: E402

__all__ = ["Compilation", "CompileError", "MavrixError", "compile_source", "transpile", "__version__"]
