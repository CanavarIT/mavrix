"""Lets Mavrix and Python programs ``use`` other ``.mvx`` files as modules."""

from __future__ import annotations

import importlib.abc
import importlib.util
import os
import sys
from typing import Optional

from .compiler import compile_source
from .diagnostics import CompileError, render


class _MavrixLoader(importlib.abc.Loader):
    def __init__(self, path: str):
        self.path = path

    def create_module(self, spec):
        return None

    def exec_module(self, module) -> None:
        with open(self.path, encoding="utf-8") as fh:
            source = fh.read()
        try:
            comp = compile_source(source, self.path)
        except CompileError as err:
            raise ImportError(
                f"Cannot use '{module.__name__}': it has errors\n{err.render(source, self.path)}"
            ) from None
        exec(comp.code(), module.__dict__)


class MavrixFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname: str, path=None, target=None):
        name = fullname.rpartition(".")[2]
        for base in (path if path is not None else sys.path) or [""]:
            base = base or os.getcwd()
            candidate = os.path.join(base, name + ".mvx")
            if os.path.isfile(candidate):
                return importlib.util.spec_from_file_location(fullname, candidate, loader=_MavrixLoader(candidate))
            pkg = os.path.join(base, name, "__init__.mvx")
            if os.path.isfile(pkg):
                return importlib.util.spec_from_file_location(
                    fullname, pkg, loader=_MavrixLoader(pkg), submodule_search_locations=[os.path.dirname(pkg)]
                )
        return None


def install() -> None:
    if not any(isinstance(f, MavrixFinder) for f in sys.meta_path):
        sys.meta_path.append(MavrixFinder())
