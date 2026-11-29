"""Lexer: turns Mavrix source text into a flat list of tokens.

Layout is *not* significant: newlines end statements (except inside brackets) and
indentation is ignored. Blocks are delimited by keywords and ``end`` in the parser.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

from .diagnostics import MavrixError

NAME, NUMBER, STRING, OP, NEWLINE, EOF = "NAME", "NUMBER", "STRING", "OP", "NEWLINE", "EOF"
COMMENT = "COMMENT"  # only produced when tokenize(..., keep_comments=True) (used by the formatter)


@dataclass
class Token:
    kind: str
    value: str
    line: int
    col: int
    end_line: int
    end_col: int

    def __repr__(self) -> str:  # compact for `mavrix tokens`
        return f"{self.kind}({self.value!r}) @{self.line}:{self.col + 1}"


_NUMBER_RE = re.compile(
    r"0[xX][0-9a-fA-F_]+|0[oO][0-7_]+|0[bB][01_]+|"
    r"(?:\d[\d_]*(?:\.[\d_]*)?|\.\d[\d_]*)(?:[eE][+-]?\d[\d_]*)?[jJ]?"
)
_STRING_PREFIXES = {"r", "u", "b", "f", "br", "rb", "fr", "rf"}
_OPS3 = {"**=", "//=", "<<=", ">>="}
_OPS2 = {"==", "!=", "<=", ">=", "+=", "-=", "*=", "/=", "%=", "//", "**", "<<", ">>", "&=", "|=", "^="}
_OPS1 = set("+-*/%<>=()[]{},:.&|^~@")
_OPEN = {"(": ")", "[": "]", "{": "}"}


def tokenize(source: str, keep_comments: bool = False) -> List[Token]:
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    toks: List[Token] = []
    stack: List[Token] = []  # open brackets
    i, n = 0, len(source)
    line, line_start = 1, 0

    def add(kind: str, value: str, start: int, sline: int, sstart: int) -> None:
        toks.append(Token(kind, value, sline, start - sstart, line, i - line_start))

    while i < n:
        c = source[i]
        if c in " \t\f":
            i += 1
        elif c == "\n":
            if not stack and toks and toks[-1].kind != NEWLINE:
                toks.append(Token(NEWLINE, "\n", line, i - line_start, line, i - line_start + 1))
            i += 1
            line += 1
            line_start = i
        elif c == "#":
            start = i
            while i < n and source[i] != "\n":
                i += 1
            if keep_comments:
                toks.append(Token(COMMENT, source[start:i].rstrip(), line, start - line_start, line, i - line_start))
        elif c == "\\" and source[i + 1 : i + 2] == "\n":
            i += 2
            line += 1
            line_start = i
        elif c.isalpha() or c == "_":
            j = i
            while j < n and (source[j].isalnum() or source[j] == "_"):
                j += 1
            word = source[i:j]
            if j < n and source[j] in "\"'" and word.lower() in _STRING_PREFIXES:
                i, line, line_start = _string(source, toks, i, j, line, line_start)
            else:
                start, i = i, j
                add(NAME, word, start, line, line_start)
        elif c in "\"'":
            i, line, line_start = _string(source, toks, i, i, line, line_start)
        elif c.isdigit() or (c == "." and source[i + 1 : i + 2].isdigit()):
            m = _NUMBER_RE.match(source, i)
            text = m.group(0)
            j = m.end()
            if j < n and (source[j].isalpha() or source[j] == "_"):
                raise MavrixError(
                    f"'{source[i:j + 1]}' is not a valid number", line, i - line_start, j + 1 - line_start,
                    "Names cannot start with a digit, and numbers cannot contain letters.",
                )
            start, i = i, j
            add(NUMBER, text, start, line, line_start)
        else:
            three, two = source[i : i + 3], source[i : i + 2]
            if three in _OPS3:
                op = three
            elif two in _OPS2:
                op = two
            elif c in _OPS1:
                op = c
            else:
                hints = {
                    ";": "Mavrix uses one statement per line, so no ';' is needed.",
                    "!": "To say 'not equal', use != (or write: is not equal to).",
                    "$": "Names can only contain letters, digits and '_'.",
                    "?": "Names can only contain letters, digits and '_'.",
                }
                raise MavrixError(
                    f"Unexpected character '{c}'", line, i - line_start, i - line_start + 1, hints.get(c)
                )
            start = i
            i += len(op)
            tok_line, tok_col = line, start - line_start
            if op in _OPEN:
                stack.append(Token(OP, op, tok_line, tok_col, line, i - line_start))
            elif op in ")]}":
                if not stack or _OPEN[stack[-1].value] != op:
                    raise MavrixError(
                        f"Unmatched '{op}'", tok_line, tok_col, tok_col + 1,
                        "Check that every bracket is closed in the right order.",
                    )
                stack.pop()
            add(OP, op, start, line, line_start)
    if stack:
        t = stack[-1]
        raise MavrixError(
            f"The '{t.value}' on this line is never closed", t.line, t.col, t.end_col,
            f"Add a matching '{_OPEN[t.value]}'.", incomplete=True,
        )
    if toks and toks[-1].kind != NEWLINE:
        toks.append(Token(NEWLINE, "\n", line, n - line_start, line, n - line_start))
    toks.append(Token(EOF, "", line, n - line_start, line, n - line_start))
    return toks


def _string(source: str, toks: List[Token], start: int, qpos: int, line: int, line_start: int):
    """Scan a string literal starting at ``start`` (quote at ``qpos``)."""
    n = len(source)
    quote = source[qpos]
    triple = source.startswith(quote * 3, qpos)
    j = qpos + (3 if triple else 1)
    sline, sstart = line, line_start
    while True:
        if j >= n:
            raise MavrixError(
                "Text is missing its closing quote", sline, start - sstart, start - sstart + (qpos - start) + 1,
                f"Add a matching {quote * (3 if triple else 1)} at the end of the text.", incomplete=triple,
            )
        c = source[j]
        if c == "\\":
            if source[j + 1 : j + 2] == "\n":
                line += 1
                line_start = j + 2
            j += 2
            continue
        if c == "\n":
            if not triple:
                raise MavrixError(
                    "Text is missing its closing quote", sline, start - sstart, qpos - sstart + 1,
                    f"Add a matching {quote} at the end of the text. (For text over several lines use three quotes.)",
                )
            line += 1
            line_start = j + 1
            j += 1
            continue
        if triple and source.startswith(quote * 3, j):
            j += 3
            break
        if not triple and c == quote:
            j += 1
            break
        j += 1
    toks.append(Token(STRING, source[start:j], sline, start - sstart, line, j - line_start))
    return j, line, line_start
