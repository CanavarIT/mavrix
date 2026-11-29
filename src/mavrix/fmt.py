"""``mavrix fmt``: one consistent style for every Mavrix program.

Rules: 4-space indentation per block, one space around operators and after commas,
no space inside brackets, two spaces before a trailing comment, at most one blank
line in a row, no trailing whitespace, one final newline.

Safety first: the formatter only runs on programs that compile, and it checks that
the formatted program has exactly the same syntax tree as the original. If that
check ever failed it would fall back to a gentler "indent only" mode, and finally
refuse - it never changes what a program does.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import List, Optional

from .diagnostics import CompileError
from .lexer import COMMENT, EOF, NAME, NEWLINE, OP, STRING, Token, tokenize
from .parser import ASSIGN_OPS, ALL_END_WORDS, parse

INDENT = "    "
OPENERS = {"if", "while", "repeat", "for", "count", "define", "class", "try", "with"}
# words that are followed by an expression (so '-' after them is a sign, and '(' gets a space)
EXPR_WORDS = {
    "say", "if", "while", "ensure", "fail", "with", "for", "in", "and", "or", "not", "is", "to", "by", "as",
    "from", "step", "times", "else", "otherwise", "then", "contains", "mod", "of", "each", "back", "delete",
    "than", "least", "most", "equal", "do", "use", "repeat", "set",
}


class FormatError(Exception):
    """The program cannot be formatted (usually because it has errors)."""


@dataclass
class _Line:
    toks: List[Token]
    first: int
    last: int
    kind: str = "code"  # code | comment
    role: str = "plain"  # open | mid | end | plain
    depth: int = 0


# ----------------------------------------------------------------------- roles
def _role(ts: List[Token]) -> str:
    t0 = ts[0]
    if t0.kind != NAME:
        return "plain"
    w = t0.value
    nxt = ts[1] if len(ts) > 1 else None
    if w == "end":
        if nxt is None or (nxt.kind == NAME and nxt.value in ALL_END_WORDS and len(ts) == 2):
            return "end"
        return "plain"
    if w in ("otherwise", "else"):
        return "mid"
    if w == "on" and nxt is not None and nxt.kind == NAME and nxt.value == "error":
        return "mid"
    if w == "always" and len(ts) == 1:
        return "mid"
    if w in OPENERS:
        if nxt is not None and nxt.kind == OP and nxt.value in ASSIGN_OPS | {".", ","}:
            return "plain"
        if w == "count":
            ok = len(ts) > 2 and nxt.kind == NAME and ts[2].kind == NAME and ts[2].value == "from"
            return "open" if ok else "plain"
        return "open"
    return "plain"


# ------------------------------------------------------------------- spacing
def _is_word(ts: List[Token], i: int) -> bool:
    t = ts[i]
    if t.kind != NAME or t.value not in EXPR_WORDS:
        return False
    return not (i > 0 and ts[i - 1].kind == OP and ts[i - 1].value == ".")  # obj.to(...) is a plain name


def render(ts: List[Token]) -> str:
    """Rebuild one statement from its tokens with canonical spacing."""
    out: List[str] = []
    stack: List[str] = []
    unary_pending = False
    for i, t in enumerate(ts):
        prev = ts[i - 1] if i else None
        v = t.value
        space = prev is not None
        if prev is not None:
            pv = prev.value
            top = stack[-1] if stack else ""
            if unary_pending:
                space = False
            elif t.kind == OP and v in ")]},":
                space = False
            elif prev.kind == OP and pv in "([{":
                space = False
            elif (t.kind == OP and v == ".") or (prev.kind == OP and pv == "."):
                space = False
            elif t.kind == OP and v == ":":
                space = top not in "{[(" or top == ""
            elif prev.kind == OP and pv == ":":
                space = top == "{" or top == ""
            elif t.kind == OP and v in ("(", "["):
                if prev.kind == NAME:
                    space = _is_word(ts, i - 1)
                elif prev.kind == STRING or (prev.kind == OP and pv in ")]}"):
                    space = False
            elif t.kind == OP and v == "=" and top == "(":
                space = False
            elif prev.kind == OP and pv == "=" and top == "(":
                space = False
        if space:
            out.append(" ")
        out.append(v)
        # bracket stack
        if t.kind == OP and v in "([{":
            stack.append(v)
        elif t.kind == OP and v in ")]}" and stack:
            stack.pop()
        # is this operator a sign / star (unary)?
        unary_pending = False
        if t.kind == OP and v in ("-", "+", "~", "*", "**"):
            if prev is None or (prev.kind == OP and prev.value not in (")", "]", "}")) or _is_word(ts, i - 1):
                unary_pending = True
    return "".join(out)


# ------------------------------------------------------------------ the pass
def _indent_of(line: str) -> int:
    return len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip())


def _logical_lines(source: str) -> List[_Line]:
    groups: List[List[Token]] = []
    cur: List[Token] = []
    for t in tokenize(source, keep_comments=True):
        if t.kind == NEWLINE:
            if cur:
                groups.append(cur)
                cur = []
        elif t.kind == EOF:
            break
        else:
            cur.append(t)
    if cur:
        groups.append(cur)
    result = []
    for g in groups:
        ln = _Line(g, g[0].line, max(t.end_line for t in g))
        if len(g) == 1 and g[0].kind == COMMENT:
            ln.kind = "comment"
        else:
            code = [t for t in g if t.kind != COMMENT]
            ln.role = _role(code)
        result.append(ln)
    return result


def _format(source: str, full: bool) -> str:
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    items = _logical_lines(source)

    depth = 0
    for it in items:
        if it.kind != "code":
            continue
        if it.role == "end":
            depth = max(0, depth - 1)
            it.depth = depth
        elif it.role == "mid":
            it.depth = max(0, depth - 1)
        elif it.role == "open":
            it.depth = depth
            depth += 1
        else:
            it.depth = depth
    # comments take the indentation of the code that follows
    for idx, it in enumerate(items):
        if it.kind != "comment":
            continue
        nxt = next((x for x in items[idx + 1:] if x.kind == "code"), None)
        if nxt is None:
            it.depth = depth
            continue
        it.depth = nxt.depth
        if nxt.role in ("end", "mid") and _indent_of(lines[it.first - 1]) > _indent_of(lines[nxt.first - 1]):
            it.depth = nxt.depth + 1  # comment belongs to the block that is closing

    out: List[str] = []
    prev: Optional[_Line] = None
    for it in items:
        gap = (it.first - prev.last - 1) if prev else 0
        if gap > 0 and prev is not None and not (prev.kind == "code" and prev.role == "open") \
                and not (it.kind == "code" and it.role == "end"):
            out.append("")
        prev = it
        indent = INDENT * it.depth
        if it.kind == "comment":
            out.append(indent + it.toks[0].value.strip())
            continue
        multi = it.last > it.first
        first_text = lines[it.first - 1]
        if multi:
            # keep the layout the author chose for statements that span several lines
            out.append(indent + first_text.strip())
            has_multiline_text = any(t.kind == STRING and t.end_line > t.line for t in it.toks)
            delta = len(indent) - _indent_of(first_text)
            for n in range(it.first + 1, it.last + 1):
                raw = lines[n - 1]
                if has_multiline_text:
                    out.append(raw)
                elif raw.strip():
                    out.append(" " * max(0, _indent_of(raw) + delta) + raw.strip())
                else:
                    out.append("")
            continue
        code = [t for t in it.toks if t.kind != COMMENT]
        comment = it.toks[-1].value if it.toks[-1].kind == COMMENT else ""
        if full:
            text = render(code) + ("  " + comment if comment else "")
        else:
            text = first_text.strip()
        out.append(indent + text)
    while out and out[0] == "":
        out.pop(0)
    return ("\n".join(out) + "\n") if out else ""


def _same_tree(a: str, b: str) -> bool:
    return ast.dump(parse(a)) == ast.dump(parse(b))


def format_source(source: str) -> str:
    """Return the formatted program. Raises :class:`FormatError` for programs with errors."""
    try:
        parse(source)
    except CompileError as err:
        raise FormatError(f"cannot format a program with errors (first: {err.diagnostics[0]})") from None
    for full in (True, False):
        try:
            result = _format(source, full)
            if _same_tree(source, result):
                return result
        except CompileError:
            continue
    raise FormatError("internal error: could not format this program safely (it was left unchanged)")
