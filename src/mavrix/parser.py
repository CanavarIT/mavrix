"""Parser: tokens -> Python ``ast`` tree (recursive descent + precedence climbing).

Every node carries the *Mavrix* line/column it came from, so runtime errors and
tracebacks of the generated code point straight back at the ``.mvx`` source.
"""

from __future__ import annotations

import ast
import difflib
import keyword
from typing import List, Optional, Sequence, Set, Tuple, Union

from .diagnostics import CompileError, MavrixError
from .lexer import EOF, NAME, NEWLINE, NUMBER, OP, STRING, Token, tokenize

# --------------------------------------------------------------------------
# Tables
# --------------------------------------------------------------------------

STATEMENT_WORDS = {
    "say", "ask", "set", "change", "increase", "decrease", "multiply", "divide",
    "if", "while", "repeat", "for", "count", "define", "class", "try", "fail",
    "use", "with", "ensure", "delete", "give", "stop", "skip", "do", "global", "nonlocal",
}

# Python words that Mavrix does not use -> what to write instead.
PYTHON_TO_MAVRIX = {
    "return": "give back", "def": "define", "elif": "otherwise if", "import": "use",
    "pass": "do nothing", "break": "stop loop", "continue": "skip", "raise": "fail",
    "assert": "ensure", "del": "delete", "except": "on error", "finally": "always",
    "None": "nothing", "True": "true", "False": "false", "lambda": "define (a named function)",
    "yield": "give back", "async": "a normal define", "await": "a normal call",
}
# Words that can never be used as a variable / function name.
RESERVED = set(keyword.kwlist) | {"otherwise"}

ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "//=", "%=", "**=", "<<=", ">>=", "&=", "|=", "^="}
AUG = {
    "+=": ast.Add, "-=": ast.Sub, "*=": ast.Mult, "/=": ast.Div, "//=": ast.FloorDiv, "%=": ast.Mod,
    "**=": ast.Pow, "<<=": ast.LShift, ">>=": ast.RShift, "&=": ast.BitAnd, "|=": ast.BitOr, "^=": ast.BitXor,
}
COMPARE_OPS = {
    "==": ast.Eq, "!=": ast.NotEq, "<": ast.Lt, ">": ast.Gt, "<=": ast.LtE, ">=": ast.GtE,
}
# Word phrases for comparisons, longest first.
PHRASES: List[Tuple[Tuple[str, ...], type]] = sorted(
    [
        (("is", "not", "equal", "to"), ast.NotEq),
        (("is", "equal", "to"), ast.Eq),
        (("is", "greater", "than", "or", "equal", "to"), ast.GtE),
        (("is", "less", "than", "or", "equal", "to"), ast.LtE),
        (("is", "greater", "than"), ast.Gt),
        (("is", "less", "than"), ast.Lt),
        (("is", "at", "least"), ast.GtE),
        (("is", "at", "most"), ast.LtE),
        (("is", "not"), ast.IsNot),
        (("is",), ast.Is),
    ],
    key=lambda p: -len(p[0]),
)
BIN_LEVELS: List[dict] = [
    {"|": ast.BitOr},
    {"^": ast.BitXor},
    {"&": ast.BitAnd},
    {"<<": ast.LShift, ">>": ast.RShift},
    {"+": ast.Add, "-": ast.Sub},
    {"*": ast.Mult, "/": ast.Div, "//": ast.FloorDiv, "%": ast.Mod, "mod": ast.Mod},
]
# which `end <word>` spellings are accepted for each block kind
END_WORDS = {
    "if": {"if"}, "while": {"while"}, "repeat": {"repeat"}, "for": {"for", "each"},
    "count": {"count", "for"}, "define": {"define", "function"}, "class": {"class"},
    "try": {"try"}, "with": {"with"},
}
ALL_END_WORDS = set().union(*END_WORDS.values())
LIST_FIELDS = {
    "body", "orelse", "finalbody", "handlers", "decorator_list", "targets", "keywords", "args", "elts",
    "type_params", "names", "bases", "posonlyargs", "kwonlyargs", "kw_defaults", "defaults", "generators",
    "ifs", "items", "values", "keys", "comparators", "ops", "type_ignores",
}


def _mk(cls, **kw):
    """Build an AST node, filling fields we don't care about with safe defaults."""
    for f in cls._fields:
        if f not in kw:
            kw[f] = [] if f in LIST_FIELDS else (ast.Load() if f == "ctx" else None)
    if cls is ast.ImportFrom:
        kw["level"] = 0
    return cls(**kw)


def _pos(x) -> Tuple[int, int]:
    return (x.line, x.col) if isinstance(x, Token) else (x.lineno, x.col_offset)


class Parser:
    def __init__(self, source: str):
        self.source = source
        self.toks: List[Token] = tokenize(source)
        self.pos = 0
        self.prev: Token = self.toks[0]
        self.errors: List[MavrixError] = []
        self.loop_depth = 0
        self.func_depth = 0
        self.handler_depth = 0

    # ------------------------------------------------------------------ helpers
    @property
    def cur(self) -> Token:
        return self.toks[self.pos]

    def peek(self, k: int = 1) -> Token:
        return self.toks[min(self.pos + k, len(self.toks) - 1)]

    def advance(self) -> Token:
        tok = self.toks[self.pos]
        if tok.kind != EOF:
            self.pos += 1
        self.prev = tok
        return tok

    def at_word(self, *words: str) -> bool:
        return self.cur.kind == NAME and self.cur.value in words

    def at_op(self, *ops: str) -> bool:
        return self.cur.kind == OP and self.cur.value in ops

    def accept_word(self, *words: str) -> Optional[Token]:
        return self.advance() if self.at_word(*words) else None

    def accept_op(self, *ops: str) -> Optional[Token]:
        return self.advance() if self.at_op(*ops) else None

    def words_ahead(self, seq: Sequence[str]) -> bool:
        return all(
            self.peek(i).kind == NAME and self.peek(i).value == w for i, w in enumerate(seq)
        )

    def describe(self, tok: Token) -> str:
        if tok.kind == NEWLINE:
            return "the end of the line"
        if tok.kind == EOF:
            return "the end of the file"
        return f"'{tok.value}'"

    def error(self, message: str, at=None, hint: Optional[str] = None, **kw) -> MavrixError:
        tok = at or self.cur
        if isinstance(tok, Token):
            line, col, end_col = tok.line, tok.col, tok.end_col if tok.end_line == tok.line else tok.col + 1
        else:
            line, col = tok.lineno, tok.col_offset
            end_col = tok.end_col_offset if getattr(tok, "end_lineno", line) == line else col + 1
        return MavrixError(message, line, col, end_col, hint, **kw)

    def expect_op(self, op: str, what: str, hint: Optional[str] = None) -> Token:
        if not self.at_op(op):
            raise self.error(f"Expected {what}, but found {self.describe(self.cur)}", hint=hint)
        return self.advance()

    def expect_word(self, word: str, what: Optional[str] = None, hint: Optional[str] = None) -> Token:
        if not self.at_word(word):
            raise self.error(
                f"Expected '{word}'{what or ''}, but found {self.describe(self.cur)}", hint=hint
            )
        return self.advance()

    def ident(self, what: str = "a name") -> Token:
        tok = self.cur
        if tok.kind != NAME:
            raise self.error(f"Expected {what}, but found {self.describe(tok)}")
        self.check_name(tok)
        return self.advance()

    def check_name(self, tok: Token) -> None:
        w = tok.value
        if w in PYTHON_TO_MAVRIX:
            raise self.error(
                f"'{w}' is a Python word - Mavrix uses '{PYTHON_TO_MAVRIX[w]}' instead", tok,
                f"Write '{PYTHON_TO_MAVRIX[w]}'.",
            )
        if w in RESERVED:
            raise self.error(f"'{w}' is a reserved word and cannot be used as a name", tok, "Pick another name.")

    def end_of_line(self, expected: Sequence[str] = (), what: str = "the end of the line") -> None:
        """Statement must end here."""
        if self.cur.kind in (NEWLINE, EOF):
            self.advance()
            return
        tok = self.cur
        hint = None
        if tok.kind == OP and tok.value == ":":
            hint = "Mavrix does not use ':' - open blocks with a word and close them with 'end'."
        elif tok.kind == OP and tok.value == "=":
            hint = "Use '==' (or 'is equal to') to compare. A single '=' is for 'set'."
        elif tok.kind == NAME and expected:
            close = difflib.get_close_matches(tok.value, expected, n=1, cutoff=0.6)
            if close:
                hint = f"Did you mean '{close[0]}'?"
        if hint is None:
            hint = "Mavrix wants one statement per line."
        exp = " or ".join(f"'{e}'" for e in expected)
        msg = f"Expected {exp + ' or ' if exp else ''}{what}, but found {self.describe(tok)}"
        raise self.error(msg, hint=hint)

    def skip_newlines(self) -> None:
        while self.cur.kind == NEWLINE:
            self.advance()

    def sync(self) -> None:
        """After an error: skip to the start of the next line."""
        while self.cur.kind not in (NEWLINE, EOF):
            self.advance()
        self.skip_newlines()

    # ---------------------------------------------------------- node construction
    def node(self, cls, start, **fields):
        n = _mk(cls, **fields)
        line, col = _pos(start)
        n.lineno, n.col_offset = line, col
        n.end_lineno, n.end_col_offset = self.prev.end_line, self.prev.end_col
        if (n.end_lineno, n.end_col_offset) < (line, col):
            n.end_lineno, n.end_col_offset = line, col
        return n

    @staticmethod
    def store(node, ctx=None):
        ctx = ctx or ast.Store
        if isinstance(node, (ast.Name, ast.Attribute, ast.Subscript)):
            node.ctx = ctx()
        elif isinstance(node, (ast.Tuple, ast.List)):
            node.ctx = ctx()
            for e in node.elts:
                Parser.store(e, ctx)
        elif isinstance(node, ast.Starred):
            node.ctx = ctx()
            Parser.store(node.value, ctx)
        return node

    def check_target(self, node, deleting: bool = False) -> None:
        if isinstance(node, (ast.Name, ast.Attribute, ast.Subscript)):
            return
        if isinstance(node, (ast.Tuple, ast.List)):
            for e in node.elts:
                self.check_target(e, deleting)
            return
        if isinstance(node, ast.Starred) and not deleting:
            self.check_target(node.value)
            return
        raise self.error(
            "You can't put a value into this", node,
            "The left side must be a name (or list item / attribute). Example: set total = 10",
        )

    # ------------------------------------------------------------------- program
    def parse_program(self) -> ast.Module:
        body: List[ast.stmt] = []
        while True:
            self.skip_newlines()
            if self.cur.kind == EOF:
                break
            term = self.block_terminator()
            if term:
                self.stray_terminator(term)
                continue
            stmt = self.statement_safe()
            if stmt is not None:
                body.append(stmt)
        if self.errors:
            raise CompileError(self.errors)
        mod = ast.Module(body=body, type_ignores=[])
        return mod

    def stray_terminator(self, term: str) -> None:
        tok = self.cur
        if not self.errors:  # otherwise it is almost certainly a knock-on error
            hints = {
                "end": "Check that every 'end' matches an opening line such as 'if', 'repeat' or 'define'.",
                "otherwise": "'otherwise' must come inside an 'if' block.",
                "on error": "'on error' must come inside a 'try' block.",
                "always": "'always' must come inside a 'try' block.",
            }
            self.errors.append(self.error(f"'{term}' has nothing to belong to", tok, hints[term]))
        self.sync()

    # -------------------------------------------------------------------- blocks
    def block_terminator(self) -> Optional[str]:
        t = self.cur
        if t.kind != NAME:
            return None
        nxt = self.peek()
        if t.value == "end":
            if nxt.kind in (NEWLINE, EOF) or (nxt.kind == NAME and nxt.value in ALL_END_WORDS and self.peek(2).kind in (NEWLINE, EOF)):
                return "end"
            return None
        if t.value in ("otherwise", "else"):
            return "otherwise"
        if t.value == "on" and nxt.kind == NAME and nxt.value == "error":
            return "on error"
        if t.value == "always" and nxt.kind in (NEWLINE, EOF):
            return "always"
        return None

    def parse_block(self, opener, kind: str, allowed: Set[str]) -> Tuple[List[ast.stmt], str]:
        """Parse statements until a terminator in ``allowed``; the terminator is *not* consumed."""
        body: List[ast.stmt] = []
        while True:
            self.skip_newlines()
            if self.cur.kind == EOF:
                err = self.error(
                    f"This '{kind}' block is never closed", opener, "Every block must finish with the word 'end'.",
                    incomplete=True,
                )
                err.suppress = bool(self.errors)  # type: ignore[attr-defined]
                raise err
            term = self.block_terminator()
            if term is None:
                stmt = self.statement_safe()
                if stmt is not None:
                    body.append(stmt)
                continue
            if term in allowed:
                return body or [self.node(ast.Pass, opener)], term
            if not self.errors:
                self.errors.append(self.error(
                    f"'{term}' cannot be used inside this '{kind}' block", self.cur,
                    "Check which block you are in, and that the earlier 'end' lines are in the right places.",
                ))
            self.sync()

    def consume_end(self, kind: str, opener) -> None:
        tok = self.advance()  # 'end'
        if self.cur.kind == NAME and self.cur.value in ALL_END_WORDS:
            word = self.cur
            if word.value not in END_WORDS[kind]:
                raise self.error(
                    f"'end {word.value}' does not match the open '{kind}' block that starts on line {_pos(opener)[0]}",
                    word, f"Write just 'end' or 'end {kind}'.",
                )
            self.advance()
        self.end_of_line()

    def header_end(self, optional: Sequence[str] = ()) -> None:
        """End of a block header line, with an optional trailing word such as 'then'."""
        if self.at_word(*optional):
            self.advance()
        self.end_of_line(expected=optional)

    # ---------------------------------------------------------------- statements
    def statement_safe(self) -> Optional[ast.stmt]:
        try:
            return self.statement()
        except MavrixError as err:
            if getattr(err, "suppress", False):
                return None
            self.errors.append(err)
            if self.cur.kind != EOF:
                self.sync()
            return None

    def statement(self) -> ast.stmt:
        tok = self.cur
        if tok.kind == NAME and tok.value in STATEMENT_WORDS and self.is_keyword_statement():
            handler = getattr(self, "st_" + tok.value)
            return handler(self.advance())
        return self.simple_statement()

    def is_keyword_statement(self) -> bool:
        """Is this word starting a Mavrix statement, or is it an ordinary variable name?"""
        w = self.cur.value
        nxt = self.peek()
        if nxt.kind == OP and nxt.value in ASSIGN_OPS | {".", ","}:
            return False
        if w == "count":
            return nxt.kind == NAME and self.peek(2).kind == NAME and self.peek(2).value == "from"
        return True

    # -- simple / assignment -----------------------------------------------------
    def simple_statement(self) -> ast.stmt:
        start = self.cur
        left = self.expr_list()
        if self.at_op("="):
            return self.assignment(start, left)
        if self.cur.kind == OP and self.cur.value in AUG:
            op = self.advance()
            if not isinstance(left, (ast.Name, ast.Attribute, ast.Subscript)):
                raise self.error("You can only change a single name, item or attribute here", left)
            value = self.expr_list()
            self.end_of_line()
            return self.node(ast.AugAssign, start, target=self.store(left), op=AUG[op.value](), value=value)
        if isinstance(left, ast.Name) and self.cur.kind in (STRING, NUMBER, NAME):
            close = difflib.get_close_matches(left.id, sorted(STATEMENT_WORDS), n=1, cutoff=0.6)
            raise self.error(
                f"'{left.id}' is not a Mavrix command", start,
                f"Did you mean '{close[0]}'?" if close else
                "A line should start with a command such as say, ask, set, if, repeat, count, define ...",
            )
        self.end_of_line(what="the end of the statement")
        return self.node(ast.Expr, start, value=left)

    def assignment(self, start, first) -> ast.stmt:
        parts = [first]
        while self.accept_op("="):
            parts.append(self.expr_list())
        self.end_of_line()
        for t in parts[:-1]:
            self.check_target(t)
            self.store(t)
        return self.node(ast.Assign, start, targets=parts[:-1], value=parts[-1])

    def st_set(self, kw: Token) -> ast.stmt:
        first = self.expr_list()
        if self.at_word("to"):
            self.advance()
            value = self.expr_list()
            self.end_of_line()
            self.check_target(first)
            self.store(first)
            return self.node(ast.Assign, kw, targets=[first], value=value)
        if not self.at_op("="):
            raise self.error(
                f"Expected '=' (or 'to') after the name, but found {self.describe(self.cur)}",
                hint="Example: set total = 10   or   set total to 10",
            )
        return self.assignment(kw, first)

    def _augment(self, kw: Token, op) -> ast.stmt:
        target = self.postfix()
        if not isinstance(target, (ast.Name, ast.Attribute, ast.Subscript)):
            raise self.error("Expected a name to change", target)
        by = f" {kw.value}"
        if not self.at_word("by"):
            raise self.error(
                f"Expected 'by' after the name, but found {self.describe(self.cur)}",
                hint=f"Example: {kw.value} score by 5",
            )
        self.advance()
        value = self.expr()
        self.end_of_line()
        return self.node(ast.AugAssign, kw, target=self.store(target), op=op(), value=value)

    def st_change(self, kw): return self._augment(kw, ast.Add)
    def st_increase(self, kw): return self._augment(kw, ast.Add)
    def st_decrease(self, kw): return self._augment(kw, ast.Sub)
    def st_multiply(self, kw): return self._augment(kw, ast.Mult)
    def st_divide(self, kw): return self._augment(kw, ast.Div)

    # -- input / output -------------------------------------------------------------
    def st_say(self, kw: Token) -> ast.stmt:
        args: List[ast.expr] = []
        if self.cur.kind not in (NEWLINE, EOF):
            args = self.expr_items()
        self.end_of_line(what="the end of the statement")
        call = self.node(ast.Call, kw, func=self.node(ast.Name, kw, id="print"), args=args, keywords=[])
        return self.node(ast.Expr, kw, value=call)

    def st_ask(self, kw: Token) -> ast.stmt:
        conv = None
        if (self.at_word("number", "decimal") and self.peek().kind == NAME
                and self.peek().value not in ("and", "or", "if", "in", "is", "not")):
            conv = "int" if self.advance().value == "number" else "float"
        target_tok = self.cur
        if target_tok.kind != NAME:
            raise self.error(
                f"Expected a name to store the answer in, but found {self.describe(target_tok)}",
                hint='Example: ask name "What is your name? "',
            )
        self.check_name(target_tok)
        self.advance()
        target = self.store(self.node(ast.Name, target_tok, id=target_tok.value))
        prompt = [] if self.cur.kind in (NEWLINE, EOF) else [self.expr()]
        self.end_of_line()
        value = self.node(ast.Call, kw, func=self.node(ast.Name, kw, id="input"), args=prompt, keywords=[])
        if conv:
            value = self.node(ast.Call, kw, func=self.node(ast.Name, kw, id=conv), args=[value], keywords=[])
        return self.node(ast.Assign, kw, targets=[target], value=value)

    # -- control flow ---------------------------------------------------------------
    def st_if(self, kw: Token) -> ast.stmt:
        node = self._if_chain(kw)
        self.consume_end("if", kw)
        return node

    def _if_chain(self, kw: Token) -> ast.If:
        cond = self.expr()
        self.header_end(("then",))
        body, term = self.parse_block(kw, "if", {"end", "otherwise"})
        orelse: List[ast.stmt] = []
        if term == "otherwise":
            self.advance()
            if self.at_word("if"):
                ifk = self.advance()
                orelse = [self._if_chain(ifk)]
            else:
                self.header_end(("then",))
                orelse, _ = self.parse_block(kw, "if", {"end"})
        return self.node(ast.If, kw, test=cond, body=body, orelse=orelse)

    def _loop_body(self, kw: Token, kind: str) -> List[ast.stmt]:
        self.loop_depth += 1
        try:
            body, _ = self.parse_block(kw, kind, {"end"})
        finally:
            self.loop_depth -= 1
        self.consume_end(kind, kw)
        return body

    def st_while(self, kw: Token) -> ast.stmt:
        cond = self.expr()
        self.header_end(("do",))
        body = self._loop_body(kw, "while")
        return self.node(ast.While, kw, test=cond, body=body)

    def st_repeat(self, kw: Token) -> ast.stmt:
        if self.at_word("forever"):
            self.advance()
            self.end_of_line()
            body = self._loop_body(kw, "repeat")
            return self.node(ast.While, kw, test=self.node(ast.Constant, kw, value=True), body=body)
        times = self.expr()
        if not self.at_word("times", "time"):
            raise self.error(
                f"Expected 'times' after the number, but found {self.describe(self.cur)}",
                hint="Example: repeat 3 times   or   repeat forever",
            )
        self.advance()
        self.end_of_line()
        body = self._loop_body(kw, "repeat")
        it = self.node(ast.Call, kw, func=self.node(ast.Name, kw, id="range"), args=[times], keywords=[])
        target = self.store(self.node(ast.Name, kw, id="_"))
        return self.node(ast.For, kw, target=target, iter=it, body=body)

    def for_target(self) -> ast.expr:
        first = self.ident("a name for each item")
        names = [self.node(ast.Name, first, id=first.value)]
        while self.accept_op(","):
            t = self.ident("a name")
            names.append(self.node(ast.Name, t, id=t.value))
        node = names[0] if len(names) == 1 else self.node(ast.Tuple, first, elts=names)
        return self.store(node)

    def st_for(self, kw: Token) -> ast.stmt:
        self.accept_word("each")
        target = self.for_target()
        if not self.at_word("in"):
            raise self.error(
                f"Expected 'in' after the name, but found {self.describe(self.cur)}",
                hint="Example: for each fruit in fruits",
            )
        self.advance()
        it = self.expr()
        self.end_of_line()
        body = self._loop_body(kw, "for")
        return self.node(ast.For, kw, target=target, iter=it, body=body)

    @staticmethod
    def _plus(node: ast.expr, delta: int) -> ast.expr:
        if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
            c = ast.Constant(value=node.value + delta, kind=None)
            ast.copy_location(c, node)
            return c
        b = ast.BinOp(left=node, op=ast.Add() if delta > 0 else ast.Sub(), right=ast.Constant(value=1, kind=None))
        ast.copy_location(b, node)
        ast.copy_location(b.right, node)
        return b

    def st_count(self, kw: Token) -> ast.stmt:
        vt = self.ident("a counter name")
        var = self.store(self.node(ast.Name, vt, id=vt.value))
        self.expect_word("from", hint="Example: count i from 1 to 10")
        start = self.expr()
        self.expect_word("to", hint="Example: count i from 1 to 10")
        stop = self.expr()
        step = None
        if self.accept_word("step"):
            step = self.expr()
        self.end_of_line()
        body = self._loop_body(kw, "count")
        if step is None:
            args = [start, self._plus(stop, 1)]
        else:
            neg = (isinstance(step, ast.UnaryOp) and isinstance(step.op, ast.USub)) or (
                isinstance(step, ast.Constant) and isinstance(step.value, (int, float)) and step.value < 0
            )
            pos = isinstance(step, ast.Constant) and isinstance(step.value, (int, float)) and step.value > 0
            if neg:
                end = self._plus(stop, -1)
            elif pos:
                end = self._plus(stop, 1)
            else:  # unknown at compile time: decide when the loop runs
                cmp = self.node(ast.Compare, kw, left=step, ops=[ast.Gt()], comparators=[ast.Constant(value=0, kind=None)])
                delta = self.node(ast.IfExp, kw, test=cmp, body=ast.Constant(value=1, kind=None), orelse=ast.Constant(value=-1, kind=None))
                end = self.node(ast.BinOp, kw, left=stop, op=ast.Add(), right=delta)
            args = [start, end, step]
        it = self.node(ast.Call, kw, func=self.node(ast.Name, kw, id="range"), args=args, keywords=[])
        return self.node(ast.For, kw, target=var, iter=it, body=body)

    def st_stop(self, kw: Token) -> ast.stmt:
        if not self.at_word("loop"):
            raise self.error("Expected 'loop' after 'stop'", hint="Write: stop loop")
        self.advance()
        self.end_of_line()
        if self.loop_depth == 0:
            raise self.error("'stop loop' can only be used inside a loop", kw, "Use it inside 'repeat', 'while', 'count' or 'for each'.")
        return self.node(ast.Break, kw)

    def st_skip(self, kw: Token) -> ast.stmt:
        self.end_of_line()
        if self.loop_depth == 0:
            raise self.error("'skip' can only be used inside a loop", kw, "Use it inside 'repeat', 'while', 'count' or 'for each'.")
        return self.node(ast.Continue, kw)

    def st_do(self, kw: Token) -> ast.stmt:
        if not self.at_word("nothing"):
            raise self.error("Expected 'nothing' after 'do'", hint="Write: do nothing")
        self.advance()
        self.end_of_line()
        return self.node(ast.Pass, kw)

    # -- functions & classes -----------------------------------------------------
    def params(self) -> ast.arguments:
        self.expect_op("(", "'(' after the function name", "Write it like this: define greet(name)")
        args: List[ast.arg] = []
        defaults: List[ast.expr] = []
        kwonly: List[ast.arg] = []
        kw_defaults: List[Optional[ast.expr]] = []
        vararg = kwarg = None
        seen: Set[str] = set()

        def new_arg(tok: Token) -> ast.arg:
            if tok.value in seen:
                raise self.error(f"The name '{tok.value}' is used twice in the inputs", tok)
            seen.add(tok.value)
            return self.node(ast.arg, tok, arg=tok.value)

        while not self.at_op(")"):
            if self.accept_op("*"):
                vararg = new_arg(self.ident())
            elif self.accept_op("**"):
                kwarg = new_arg(self.ident())
            else:
                tok = self.ident("an input name")
                a = new_arg(tok)
                default = None
                if self.accept_op("="):
                    default = self.expr()
                if vararg is not None:
                    kwonly.append(a)
                    kw_defaults.append(default)
                else:
                    if default is not None:
                        defaults.append(default)
                    elif defaults:
                        raise self.error(
                            f"'{tok.value}' needs a default value because the input before it has one", tok,
                            f"Write {tok.value} = something, or move it earlier.",
                        )
                    args.append(a)
            if not self.accept_op(","):
                break
        self.expect_op(")", "')' to close the inputs", "Separate inputs with commas.")
        return _mk(ast.arguments, posonlyargs=[], args=args, vararg=vararg, kwonlyargs=kwonly,
                   kw_defaults=kw_defaults, kwarg=kwarg, defaults=defaults)

    def st_define(self, kw: Token) -> ast.stmt:
        name = self.ident("a function name")
        if not self.at_op("("):
            raise self.error(
                "A function needs parentheses after its name", self.cur if self.cur.kind != NEWLINE else name,
                "Write it like this: define greet(name)   (use define greet() for no inputs).",
            )
        args = self.params()
        self.end_of_line()
        saved = (self.loop_depth, self.handler_depth)
        self.loop_depth = self.handler_depth = 0
        self.func_depth += 1
        try:
            body, _ = self.parse_block(kw, "define", {"end"})
        finally:
            self.func_depth -= 1
            self.loop_depth, self.handler_depth = saved
        self.consume_end("define", kw)
        return self.node(ast.FunctionDef, kw, name=name.value, args=args, body=body or [self.node(ast.Pass, kw)])

    def st_give(self, kw: Token) -> ast.stmt:
        if not self.at_word("back"):
            raise self.error("Expected 'back' after 'give'", hint="Write: give back value")
        self.advance()
        value = None if self.cur.kind in (NEWLINE, EOF) else self.expr_list()
        self.end_of_line()
        if self.func_depth == 0:
            raise self.error("'give back' can only be used inside a 'define' block", kw, "It sends a result out of a function.")
        return self.node(ast.Return, kw, value=value)

    def st_class(self, kw: Token) -> ast.stmt:
        name = self.ident("a class name")
        bases: List[ast.expr] = []
        if self.accept_op("("):
            while not self.at_op(")"):
                bases.append(self.expr())
                if not self.accept_op(","):
                    break
            self.expect_op(")", "')' to close the parent classes")
        self.end_of_line()
        saved = (self.loop_depth, self.handler_depth, self.func_depth)
        self.loop_depth = self.handler_depth = self.func_depth = 0
        try:
            body, _ = self.parse_block(kw, "class", {"end"})
        finally:
            self.loop_depth, self.handler_depth, self.func_depth = saved
        self.consume_end("class", kw)
        return self.node(ast.ClassDef, kw, name=name.value, bases=bases, body=body or [self.node(ast.Pass, kw)])

    # -- errors -----------------------------------------------------------------------
    def st_try(self, kw: Token) -> ast.stmt:
        self.end_of_line()
        body, term = self.parse_block(kw, "try", {"end", "on error", "always"})
        handlers: List[ast.ExceptHandler] = []
        final: List[ast.stmt] = []
        while term == "on error":
            on = self.advance()
            self.advance()  # 'error'
            etype: Optional[ast.expr] = None
            name = None
            if self.cur.kind not in (NEWLINE, EOF) and not self.at_word("as"):
                etype = self.expr_list()
            if self.accept_word("as"):
                name = self.ident("a name for the error").value
            self.end_of_line()
            if etype is None:
                etype = self.node(ast.Name, on, id="Exception")
            self.handler_depth += 1
            try:
                hbody, term = self.parse_block(kw, "try", {"end", "on error", "always"})
            finally:
                self.handler_depth -= 1
            handlers.append(self.node(ast.ExceptHandler, on, type=etype, name=name, body=hbody or [self.node(ast.Pass, on)]))
        if term == "always":
            self.advance()
            self.end_of_line()
            final, term = self.parse_block(kw, "try", {"end"})
        self.consume_end("try", kw)
        if not handlers and not final:
            raise self.error("A 'try' block needs an 'on error' or 'always' part", kw, "Add 'on error' to say what to do when something fails.")
        return self.node(ast.Try, kw, body=body or [self.node(ast.Pass, kw)], handlers=handlers, orelse=[], finalbody=final)

    def st_fail(self, kw: Token) -> ast.stmt:
        if self.cur.kind in (NEWLINE, EOF):
            self.end_of_line()
            if self.handler_depth == 0:
                raise self.error("A bare 'fail' only works inside an 'on error' block", kw, 'Write a message: fail "something went wrong"')
            return self.node(ast.Raise, kw, exc=None, cause=None)
        value = self.expr()
        self.end_of_line()
        if not self.looks_like_exception(value):
            value = self.node(ast.Call, kw, func=self.node(ast.Name, kw, id="Exception"), args=[value], keywords=[])
        return self.node(ast.Raise, kw, exc=value, cause=None)

    @staticmethod
    def looks_like_exception(node: ast.expr) -> bool:
        """`fail ValueError("x")` raises as written; `fail "x"` becomes Exception("x")."""
        while isinstance(node, ast.Call):
            node = node.func
        name = node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else ""
        return name[:1].isupper()

    def st_ensure(self, kw: Token) -> ast.stmt:
        test = self.expr()
        msg = self.expr() if self.accept_op(",") else None
        self.end_of_line()
        return self.node(ast.Assert, kw, test=test, msg=msg)

    def st_delete(self, kw: Token) -> ast.stmt:
        targets = self.expr_items()
        self.end_of_line()
        for t in targets:
            self.check_target(t, deleting=True)
            self.store(t, ast.Del)
        return self.node(ast.Delete, kw, targets=targets)

    def _scope(self, kw: Token, cls) -> ast.stmt:
        names = [self.ident().value]
        while self.accept_op(","):
            names.append(self.ident().value)
        self.end_of_line()
        return self.node(cls, kw, names=names)

    def st_global(self, kw): return self._scope(kw, ast.Global)
    def st_nonlocal(self, kw): return self._scope(kw, ast.Nonlocal)

    # -- modules ------------------------------------------------------------------------
    def dotted(self) -> str:
        parts = [self.ident("a module name").value]
        while self.accept_op("."):
            parts.append(self.ident("a name").value)
        return ".".join(parts)

    def st_use(self, kw: Token) -> ast.stmt:
        star = self.accept_op("*")
        items: List[Tuple[str, Optional[str]]] = []
        if not star:
            while True:
                name = self.dotted()
                alias = self.ident("a name").value if self.accept_word("as") else None
                items.append((name, alias))
                if not self.accept_op(","):
                    break
        if self.at_word("from"):
            self.advance()
            module = self.dotted()
            self.end_of_line()
            names = [ast.alias(name="*", asname=None)] if star else [ast.alias(name=n, asname=a) for n, a in items]
            for (n, _), al in zip(items, names):
                if "." in n:
                    raise self.error(f"'{n}' is not a simple name", kw, "After 'from', list plain names: use sqrt, pi from math")
            return self.node(ast.ImportFrom, kw, module=module, names=names)
        if star:
            raise self.error("Expected 'from' after '*'", hint="Example: use * from math")
        self.end_of_line()
        return self.node(ast.Import, kw, names=[ast.alias(name=n, asname=a) for n, a in items])

    def st_with(self, kw: Token) -> ast.stmt:
        items = []
        while True:
            ctx = self.expr()
            var = None
            if self.accept_word("as"):
                t = self.ident("a name")
                var = self.store(self.node(ast.Name, t, id=t.value))
            items.append(ast.withitem(context_expr=ctx, optional_vars=var))
            if not self.accept_op(","):
                break
        self.end_of_line()
        body, _ = self.parse_block(kw, "with", {"end"})
        self.consume_end("with", kw)
        return self.node(ast.With, kw, items=items, body=body or [self.node(ast.Pass, kw)])

    # --------------------------------------------------------------- expressions
    def expr_items(self) -> List[ast.expr]:
        items = [self.star_or_expr()]
        while self.accept_op(","):
            if self.cur.kind in (NEWLINE, EOF) or self.at_op("=", ")"):
                break
            items.append(self.star_or_expr())
        return items

    def star_or_expr(self) -> ast.expr:
        if self.at_op("*"):
            st = self.advance()
            return self.node(ast.Starred, st, value=self.bitor(), ctx=ast.Load())
        return self.expr()

    def expr_list(self) -> ast.expr:
        start = self.cur
        first = self.star_or_expr()
        if not self.at_op(","):
            return first
        elts = [first]
        while self.accept_op(","):
            if self.cur.kind in (NEWLINE, EOF) or self.at_op("=") or self.cur.kind == OP and self.cur.value in ASSIGN_OPS:
                break
            elts.append(self.star_or_expr())
        return self.node(ast.Tuple, start, elts=elts)

    def expr(self) -> ast.expr:
        body = self.or_expr()
        if self.at_word("if"):
            self.advance()
            test = self.or_expr()
            if not self.at_word("else", "otherwise"):
                raise self.error(
                    f"Expected 'else' to finish this if-expression, but found {self.describe(self.cur)}",
                    hint='Example: say "yes" if x > 3 else "no"',
                )
            self.advance()
            orelse = self.expr()
            return self.node(ast.IfExp, body, test=test, body=body, orelse=orelse)
        return body

    def or_expr(self) -> ast.expr:
        left = self.and_expr()
        if self.at_word("or"):
            vals = [left]
            while self.accept_word("or"):
                vals.append(self.and_expr())
            return self.node(ast.BoolOp, left, op=ast.Or(), values=vals)
        return left

    def and_expr(self) -> ast.expr:
        left = self.not_expr()
        if self.at_word("and"):
            vals = [left]
            while self.accept_word("and"):
                vals.append(self.not_expr())
            return self.node(ast.BoolOp, left, op=ast.And(), values=vals)
        return left

    def not_expr(self) -> ast.expr:
        if self.at_word("not"):
            tok = self.advance()
            return self.node(ast.UnaryOp, tok, op=ast.Not(), operand=self.not_expr())
        return self.comparison()

    def comparison(self) -> ast.expr:
        left = self.binary(0)
        ops: List[ast.cmpop] = []
        comps: List[ast.expr] = []
        while True:
            op = self.compare_op()
            if op is None:
                if self.at_word("contains") or self.words_ahead(("does", "not", "contain")):
                    neg = self.at_word("does")
                    for _ in range(3 if neg else 1):
                        self.advance()
                    item = self.binary(0)
                    left = self.node(ast.Compare, left, left=item, ops=[ast.NotIn() if neg else ast.In()], comparators=[left])
                    return left
                break
            ops.append(op)
            comps.append(self.binary(0))
        if not ops:
            return left
        # For beginners 'is' means "equals". Identity is kept only for 'is [not] nothing'.
        operands = [left] + comps
        for i, op in enumerate(ops):
            pair = operands[i : i + 2]
            if any(isinstance(x, ast.Constant) and x.value is None for x in pair):
                continue
            if isinstance(op, ast.Is):
                ops[i] = ast.Eq()
            elif isinstance(op, ast.IsNot):
                ops[i] = ast.NotEq()
        return self.node(ast.Compare, left, left=left, ops=ops, comparators=comps)

    def compare_op(self) -> Optional[ast.cmpop]:
        t = self.cur
        if t.kind == OP and t.value in COMPARE_OPS:
            self.advance()
            return COMPARE_OPS[t.value]()
        if t.kind != NAME:
            return None
        if t.value == "in":
            self.advance()
            return ast.In()
        if t.value == "not" and self.peek().kind == NAME and self.peek().value == "in":
            self.advance(); self.advance()
            return ast.NotIn()
        if t.value == "is":
            for words, cls in PHRASES:
                if self.words_ahead(words):
                    for _ in words:
                        self.advance()
                    return cls()
        return None

    def binary(self, level: int) -> ast.expr:
        if level >= len(BIN_LEVELS):
            return self.unary()
        ops = BIN_LEVELS[level]
        left = self.binary(level + 1)
        while (self.cur.kind == OP and self.cur.value in ops) or (self.cur.kind == NAME and self.cur.value in ops):
            op = self.advance().value
            right = self.binary(level + 1)
            left = self.node(ast.BinOp, left, left=left, op=ops[op](), right=right)
        return left

    def bitor(self) -> ast.expr:
        return self.binary(0)

    def unary(self) -> ast.expr:
        t = self.cur
        if t.kind == OP and t.value in ("-", "+", "~"):
            self.advance()
            cls = {"-": ast.USub, "+": ast.UAdd, "~": ast.Invert}[t.value]
            return self.node(ast.UnaryOp, t, op=cls(), operand=self.unary())
        if t.kind == NAME and t.value == "length" and self.peek().kind == NAME and self.peek().value == "of":
            self.advance(); self.advance()
            operand = self.unary()
            return self.node(ast.Call, t, func=self.node(ast.Name, t, id="len"), args=[operand], keywords=[])
        return self.power()

    def power(self) -> ast.expr:
        base = self.postfix()
        if self.at_op("**"):
            self.advance()
            return self.node(ast.BinOp, base, left=base, op=ast.Pow(), right=self.unary())
        return base

    def postfix(self) -> ast.expr:
        node = self.atom()
        while True:
            if self.at_op("("):
                self.advance()
                args, kws = self.call_args(node)
                self.expect_op(")", "')' to close the call", "Check that every '(' has a matching ')'.")
                node = self.node(ast.Call, node, func=node, args=args, keywords=kws)
            elif self.at_op("["):
                self.advance()
                sl = self.subscript()
                self.expect_op("]", "']'")
                node = self.node(ast.Subscript, node, value=node, slice=sl, ctx=ast.Load())
            elif self.at_op("."):
                self.advance()
                if self.cur.kind != NAME:
                    raise self.error(f"Expected a name after '.', but found {self.describe(self.cur)}")
                attr = self.advance()
                node = self.node(ast.Attribute, node, value=node, attr=attr.value, ctx=ast.Load())
            else:
                return node

    def call_args(self, func) -> Tuple[List[ast.expr], List[ast.keyword]]:
        args: List[ast.expr] = []
        kws: List[ast.keyword] = []
        while not self.at_op(")"):
            if self.cur.kind == NEWLINE:
                break
            if self.at_op("**"):
                st = self.advance()
                kws.append(ast.keyword(arg=None, value=self.expr()))
            elif self.cur.kind == NAME and self.peek().kind == OP and self.peek().value == "=":
                name = self.advance()
                self.advance()
                kws.append(ast.keyword(arg=name.value, value=self.expr()))
            else:
                a = self.star_or_expr()
                if self.at_word("for"):
                    a = self.comprehension(ast.GeneratorExp, a, a)
                args.append(a)
            if not self.accept_op(","):
                break
        return args, kws

    def subscript(self) -> ast.expr:
        start = self.cur
        first = self.slice_item()
        if not self.at_op(","):
            return first
        elts = [first]
        while self.accept_op(","):
            if self.at_op("]"):
                break
            elts.append(self.slice_item())
        return self.node(ast.Tuple, start, elts=elts, ctx=ast.Load())

    def slice_item(self) -> ast.expr:
        start = self.cur
        lower = None if self.at_op(":") else self.expr()
        if not self.at_op(":"):
            return lower
        self.advance()
        upper = step = None
        if not self.at_op(":", "]", ","):
            upper = self.expr()
        if self.accept_op(":"):
            if not self.at_op("]", ","):
                step = self.expr()
        return self.node(ast.Slice, start, lower=lower, upper=upper, step=step)

    # ---- atoms
    def atom(self) -> ast.expr:
        t = self.cur
        if t.kind == NUMBER:
            self.advance()
            return self.node(ast.Constant, t, value=self.number(t))
        if t.kind == STRING:
            self.advance()
            return self.string(t)
        if t.kind == NAME:
            return self.name_atom(t)
        if t.kind == OP:
            if t.value == "(":
                return self.paren()
            if t.value == "[":
                return self.list_display()
            if t.value == "{":
                return self.brace_display()
        raise self.error(
            f"Expected a value, but found {self.describe(t)}",
            hint=self.value_hint(t),
        )

    def value_hint(self, t: Token) -> Optional[str]:
        if t.kind == NEWLINE or t.kind == EOF:
            return "This line seems to stop in the middle - something is missing at the end."
        if t.kind == NAME and t.value in ("then", "times", "to", "by", "from", "as", "step"):
            return f"'{t.value}' is in the wrong place, or the value before it is missing."
        return None

    def number(self, t: Token):
        try:
            return ast.literal_eval(t.value)
        except (ValueError, SyntaxError):
            raise self.error(f"'{t.value}' is not a valid number", t, "Numbers cannot start with extra zeros, e.g. write 7 not 07.")

    def string(self, t: Token) -> ast.expr:
        try:
            tree = ast.parse(t.value, mode="eval").body
        except SyntaxError as e:
            raise self.error(f"This text is not valid: {e.msg}", t, "Check the {braces} inside the f-string.")
        for n in ast.walk(tree):
            n.lineno, n.col_offset, n.end_lineno, n.end_col_offset = t.line, t.col, t.end_line, t.end_col
        return tree

    def name_atom(self, t: Token) -> ast.expr:
        w = t.value
        if w == "true" or w == "false":
            self.advance()
            return self.node(ast.Constant, t, value=(w == "true"))
        if w == "nothing":
            self.advance()
            return self.node(ast.Constant, t, value=None)
        if w in PYTHON_TO_MAVRIX:
            self.check_name(t)
        if w in RESERVED:
            raise self.error(
                f"Expected a value, but found '{w}'", t,
                self.value_hint(t) or f"'{w}' is a reserved word and cannot be used as a name.",
            )
        self.advance()
        return self.node(ast.Name, t, id=w, ctx=ast.Load())

    def paren(self) -> ast.expr:
        lp = self.advance()
        if self.accept_op(")"):
            return self.node(ast.Tuple, lp, elts=[], ctx=ast.Load())
        first = self.star_or_expr()
        if self.at_word("for"):
            node = self.comprehension(ast.GeneratorExp, first, first)
            self.expect_op(")", "')'")
            return node
        if self.at_op(","):
            elts = [first]
            while self.accept_op(","):
                if self.at_op(")"):
                    break
                elts.append(self.star_or_expr())
            self.expect_op(")", "')' to close the tuple", "Check that every '(' has a matching ')'.")
            return self.node(ast.Tuple, lp, elts=elts, ctx=ast.Load())
        self.expect_op(")", "')'", "Check that every '(' has a matching ')'.")
        return first

    def list_display(self) -> ast.expr:
        lb = self.advance()
        if self.accept_op("]"):
            return self.node(ast.List, lb, elts=[], ctx=ast.Load())
        first = self.star_or_expr()
        if self.at_word("for"):
            node = self.comprehension(ast.ListComp, first, first)
            self.expect_op("]", "']'")
            return node
        elts = [first]
        while self.accept_op(","):
            if self.at_op("]"):
                break
            elts.append(self.star_or_expr())
        self.expect_op("]", "']' to close the list", "Separate list items with commas.")
        return self.node(ast.List, lb, elts=elts, ctx=ast.Load())

    def brace_display(self) -> ast.expr:
        lb = self.advance()
        if self.accept_op("}"):
            return self.node(ast.Dict, lb, keys=[], values=[])
        if self.at_op("**"):
            self.advance()
            keys: List[Optional[ast.expr]] = [None]
            values = [self.bitor()]
            return self._dict_rest(lb, keys, values)
        first = self.expr()
        if self.at_op(":"):
            self.advance()
            val = self.expr()
            if self.at_word("for"):
                node = self.comprehension(ast.DictComp, first, first, value=val)
                self.expect_op("}", "'}'")
                return node
            return self._dict_rest(lb, [first], [val])
        if self.at_word("for"):
            node = self.comprehension(ast.SetComp, first, first)
            self.expect_op("}", "'}'")
            return node
        elts = [first]
        while self.accept_op(","):
            if self.at_op("}"):
                break
            elts.append(self.expr())
        self.expect_op("}", "'}'", "A dictionary needs 'key: value' pairs; a set just lists values.")
        return self.node(ast.Set, lb, elts=elts)

    def _dict_rest(self, lb, keys, values) -> ast.expr:
        while self.accept_op(","):
            if self.at_op("}"):
                break
            if self.accept_op("**"):
                keys.append(None)
                values.append(self.bitor())
                continue
            k = self.expr()
            self.expect_op(":", "':' between a key and its value", "Example: {\"name\": \"Ada\"}")
            keys.append(k)
            values.append(self.expr())
        self.expect_op("}", "'}' to close the dictionary", "Separate pairs with commas.")
        return self.node(ast.Dict, lb, keys=keys, values=values)

    def comprehension(self, cls, elt, start, value=None) -> ast.expr:
        gens: List[ast.comprehension] = []
        while self.at_word("for"):
            self.advance()
            self.accept_word("each")
            target = self.for_target()
            if not self.at_word("in"):
                raise self.error(f"Expected 'in', but found {self.describe(self.cur)}", hint="Example: [x * 2 for each x in numbers]")
            self.advance()
            it = self.or_expr()
            ifs = []
            while self.at_word("if"):
                self.advance()
                ifs.append(self.or_expr())
            gens.append(ast.comprehension(target=target, iter=it, ifs=ifs, is_async=0))
        if cls is ast.DictComp:
            return self.node(cls, start, key=elt, value=value, generators=gens)
        return self.node(cls, start, elt=elt, generators=gens)


def parse(source: str) -> ast.Module:
    """Parse Mavrix ``source`` into a Python ``ast.Module`` (raises ``CompileError``)."""
    try:
        p = Parser(source)
    except MavrixError as err:
        raise CompileError([err])
    try:
        return p.parse_program()
    except MavrixError as err:  # a failure that was not recovered (e.g. EOF)
        p.errors.append(err)
        raise CompileError(p.errors)
