"""A small Language Server (LSP over stdio) for Mavrix: ``mavrix lsp``.

Gives any LSP-capable editor live error/warning squiggles, formatting, completion,
hover help and a document outline - with no third-party dependencies.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from typing import Any, Dict, List, Optional

from . import __version__
from .compiler import compile_source
from .diagnostics import CompileError, MavrixError
from .fmt import FormatError, format_source

ERROR, WARNING = 1, 2
KIND_FUNCTION, KIND_CLASS, KIND_VARIABLE, KIND_KEYWORD, KIND_SNIPPET = 3, 7, 6, 14, 15

# (label, snippet, documentation)
SNIPPETS = [
    ("if", "if ${1:condition} then\n\t$0\nend", "Run code only when a condition is true."),
    ("otherwise if", "otherwise if ${1:condition} then\n\t$0", "Another condition for an 'if'."),
    ("otherwise", "otherwise\n\t$0", "What to do when no condition matched."),
    ("repeat times", "repeat ${1:3} times\n\t$0\nend", "Repeat a block a fixed number of times."),
    ("repeat forever", "repeat forever\n\t$0\nend", "Repeat until 'stop loop'."),
    ("while", "while ${1:condition}\n\t$0\nend", "Repeat while a condition is true."),
    ("for each", "for each ${1:item} in ${2:items}\n\t$0\nend", "Go through every item of a list."),
    ("count", "count ${1:i} from ${2:1} to ${3:10}\n\t$0\nend", "Count from one number to another (last included)."),
    ("define", "define ${1:name}(${2:inputs})\n\t$0\nend", "Create a function."),
    ("class", "class ${1:Name}\n\tdefine __init__(self${2})\n\t\t$0\n\tend\nend", "Create a class."),
    ("try", "try\n\t$1\non error as ${2:problem}\n\t$0\nend", "Run code and handle errors."),
    ("say", "say ${1:\"text\"}", "Show something on the screen."),
    ("ask", "ask ${1:name} \"${2:Question? }\"", "Ask the user to type something."),
    ("ask number", "ask number ${1:n} \"${2:Number? }\"", "Ask for a whole number."),
    ("set", "set ${1:name} = ${2:value}", "Create or change a variable."),
]
KEYWORDS = {
    "say": "**say** *values* – show values on the screen (Python `print`).",
    "ask": "**ask** [number|decimal] *name* \"prompt\" – read what the user types into a variable.",
    "set": "**set** *name* = *value* – create or change a variable.",
    "change": "**change** *name* **by** *amount* – add to a variable (`increase` is the same).",
    "increase": "**increase** *name* **by** *amount* – add to a variable.",
    "decrease": "**decrease** *name* **by** *amount* – subtract from a variable.",
    "multiply": "**multiply** *name* **by** *amount*.",
    "divide": "**divide** *name* **by** *amount*.",
    "if": "**if** *condition* **then** … **otherwise if** … **otherwise** … **end**",
    "otherwise": "Alternative branch of an `if` (also: `otherwise if condition then`).",
    "while": "**while** *condition* … **end** – repeat while the condition is true.",
    "repeat": "**repeat** *N* **times** … **end**, or **repeat forever** … **end**.",
    "for": "**for each** *item* **in** *collection* … **end**",
    "each": "Used in `for each item in collection`.",
    "count": "**count** *i* **from** *a* **to** *b* [**step** *s*] … **end** – the last number is included.",
    "define": "**define** *name*(*inputs*) … **end** – create a function. Use **give back** to return a result.",
    "give": "**give back** *value* – send a result out of a function.",
    "class": "**class** *Name*[(*Parent*)] … **end**",
    "try": "**try** … **on error** [*Type*] [**as** *e*] … **always** … **end**",
    "always": "Part of `try` that always runs.",
    "fail": "**fail** \"message\" – raise an error.",
    "ensure": "**ensure** *condition*[, \"message\"] – stop with an error when the condition is false.",
    "use": "**use** *module* · **use** *a, b* **from** *module* – import code.",
    "with": "**with** *thing* [**as** *name*] … **end** – e.g. open a file and close it automatically.",
    "end": "Closes the block opened by `if`, `repeat`, `define`, … (may be written `end if`).",
    "stop": "**stop loop** – leave the loop now.",
    "skip": "**skip** – jump to the next round of the loop.",
    "do": "**do nothing** – an empty statement.",
    "contains": "*list* **contains** *x* – true when *x* is in the list or text.",
    "length": "**length of** *x* – the number of items (Python `len`).",
    "mod": "*a* **mod** *b* – the remainder of a division.",
    "true": "The value *true*.",
    "false": "The value *false*.",
    "nothing": "The value *nothing* (no value).",
    "global": "**global** *name* – let a function change a variable defined outside.",
    "delete": "**delete** *name* – remove a variable or an item.",
}
_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _u16(text: str, col: int) -> int:
    """Convert a character column to an LSP (UTF-16) column."""
    return len(text[:col].encode("utf-16-le")) // 2


def _from_u16(text: str, units: int) -> int:
    n = 0
    for i, ch in enumerate(text):
        if n >= units:
            return i
        n += 2 if ord(ch) > 0xFFFF else 1
    return len(text)


class Server:
    def __init__(self, stdin=None, stdout=None):
        self.inp = stdin or sys.stdin.buffer
        self.out = stdout or sys.stdout.buffer
        self.docs: Dict[str, str] = {}
        self.trees: Dict[str, ast.Module] = {}  # last version that parsed
        self.shutdown = False

    # ---------------------------------------------------------------- transport
    def read(self) -> Optional[Dict[str, Any]]:
        length = None
        while True:
            line = self.inp.readline()
            if not line:
                return None
            line = line.decode("ascii", "replace").strip()
            if not line:
                break
            if line.lower().startswith("content-length:"):
                length = int(line.split(":", 1)[1])
        if length is None:
            return None
        return json.loads(self.inp.read(length).decode("utf-8"))

    def send(self, msg: Dict[str, Any]) -> None:
        body = json.dumps({"jsonrpc": "2.0", **msg}).encode("utf-8")
        self.out.write(b"Content-Length: " + str(len(body)).encode("ascii") + b"\r\n\r\n" + body)
        self.out.flush()

    def reply(self, req_id, result=None) -> None:
        self.send({"id": req_id, "result": result})

    def notify(self, method: str, params: Any) -> None:
        self.send({"method": method, "params": params})

    def run(self) -> int:
        while True:
            msg = self.read()
            if msg is None:
                return 0 if self.shutdown else 1
            if self.handle(msg) is False:
                return 0 if self.shutdown else 1

    # ----------------------------------------------------------------- dispatch
    def handle(self, msg: Dict[str, Any]):
        method = msg.get("method")
        params = msg.get("params") or {}
        req_id = msg.get("id")
        handler = getattr(self, "on_" + (method or "").replace("/", "_").replace("$", ""), None)
        if method == "exit":
            return False
        if handler is None:
            if req_id is not None:  # unknown request
                self.send({"id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})
            return None
        result = handler(params)
        if req_id is not None:
            self.reply(req_id, result)
        return None

    # ----------------------------------------------------------------- lifecycle
    def on_initialize(self, params):
        return {
            "capabilities": {
                "textDocumentSync": {"openClose": True, "change": 1, "save": {"includeText": False}},
                "documentFormattingProvider": True,
                "completionProvider": {"triggerCharacters": []},
                "hoverProvider": True,
                "documentSymbolProvider": True,
            },
            "serverInfo": {"name": "mavrix", "version": __version__},
        }

    def on_initialized(self, params):
        return None

    def on_shutdown(self, params):
        self.shutdown = True
        return None

    # ---------------------------------------------------------------- documents
    def on_textDocument_didOpen(self, params):
        doc = params["textDocument"]
        self.docs[doc["uri"]] = doc["text"]
        self.analyse(doc["uri"])

    def on_textDocument_didChange(self, params):
        uri = params["textDocument"]["uri"]
        changes = params.get("contentChanges") or []
        if changes:
            self.docs[uri] = changes[-1]["text"]  # full-document sync
        self.analyse(uri)

    def on_textDocument_didSave(self, params):
        self.analyse(params["textDocument"]["uri"])

    def on_textDocument_didClose(self, params):
        uri = params["textDocument"]["uri"]
        self.docs.pop(uri, None)
        self.trees.pop(uri, None)
        self.notify("textDocument/publishDiagnostics", {"uri": uri, "diagnostics": []})

    # -------------------------------------------------------------- diagnostics
    def diagnostics(self, uri: str) -> List[Dict[str, Any]]:
        source = self.docs.get(uri, "")
        lines = source.split("\n")
        try:
            comp = compile_source(source, uri)
            problems: List[MavrixError] = list(comp.warnings)
            self.trees[uri] = comp.module
        except CompileError as err:
            problems = err.diagnostics
        result = []
        for d in problems:
            line = max(d.line - 1, 0)
            text = lines[line] if line < len(lines) else ""
            result.append({
                "range": {
                    "start": {"line": line, "character": _u16(text, d.col)},
                    "end": {"line": line, "character": _u16(text, max(d.end_col, d.col + 1))},
                },
                "severity": ERROR if d.severity == "error" else WARNING,
                "source": "mavrix",
                "message": d.message + (f"\nHint: {d.hint}" if d.hint else ""),
            })
        return result

    def analyse(self, uri: str) -> None:
        self.notify("textDocument/publishDiagnostics", {"uri": uri, "diagnostics": self.diagnostics(uri)})

    # --------------------------------------------------------------- formatting
    def on_textDocument_formatting(self, params):
        uri = params["textDocument"]["uri"]
        source = self.docs.get(uri, "")
        try:
            formatted = format_source(source)
        except FormatError:
            return []  # never touch a program that has errors
        if formatted == source:
            return []
        lines = source.split("\n")
        end = {"line": len(lines) - 1, "character": _u16(lines[-1], len(lines[-1]))}
        return [{"range": {"start": {"line": 0, "character": 0}, "end": end}, "newText": formatted}]

    # --------------------------------------------------------------- completion
    def names(self, uri: str):
        tree = self.trees.get(uri)
        found: Dict[str, int] = {}
        if tree is not None:
            for n in ast.walk(tree):
                if isinstance(n, ast.FunctionDef):
                    found.setdefault(n.name, KIND_FUNCTION)
                elif isinstance(n, ast.ClassDef):
                    found.setdefault(n.name, KIND_CLASS)
                elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    found.setdefault(n.id, KIND_VARIABLE)
        return found

    def on_textDocument_completion(self, params):
        uri = params["textDocument"]["uri"]
        items: List[Dict[str, Any]] = []
        for label, snippet, doc in SNIPPETS:
            items.append({"label": label, "kind": KIND_SNIPPET, "insertText": snippet, "insertTextFormat": 2,
                          "documentation": {"kind": "markdown", "value": doc}})
        for w in ("and", "or", "not", "in", "is", "then", "to", "by", "step", "times", "contains", "mod", "length of",
                  "is at least", "is at most", "is greater than", "is less than", "is equal to", "is not equal to",
                  "give back", "stop loop", "skip", "do nothing", "fail", "ensure", "use", "with", "always",
                  "on error", "end", "true", "false", "nothing", "change", "increase", "decrease"):
            items.append({"label": w, "kind": KIND_KEYWORD})
        for name, kind in sorted(self.names(uri).items()):
            items.append({"label": name, "kind": kind})
        return {"isIncomplete": False, "items": items}

    # -------------------------------------------------------------------- hover
    def on_textDocument_hover(self, params):
        uri = params["textDocument"]["uri"]
        pos = params["position"]
        lines = self.docs.get(uri, "").split("\n")
        if pos["line"] >= len(lines):
            return None
        text = lines[pos["line"]]
        col = _from_u16(text, pos["character"])
        for m in _WORD.finditer(text):
            if m.start() <= col <= m.end():
                doc = KEYWORDS.get(m.group(0))
                if doc:
                    return {"contents": {"kind": "markdown", "value": doc}}
        return None

    # ------------------------------------------------------------------ outline
    def on_textDocument_documentSymbol(self, params):
        uri = params["textDocument"]["uri"]
        tree = self.trees.get(uri)
        if tree is None:
            return []
        lines = self.docs.get(uri, "").split("\n")

        def rng(node):
            end_line = (getattr(node, "end_lineno", None) or node.lineno) - 1
            end_text = lines[end_line] if end_line < len(lines) else ""
            return {"start": {"line": node.lineno - 1, "character": 0},
                    "end": {"line": end_line, "character": _u16(end_text, len(end_text))}}

        def symbols(body):
            out = []
            for node in body:
                if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                    r = rng(node)
                    out.append({
                        "name": node.name,
                        "kind": 12 if isinstance(node, ast.FunctionDef) else 5,
                        "range": r, "selectionRange": r,
                        "children": symbols(node.body),
                    })
            return out

        return symbols(tree.body)


def serve() -> int:
    return Server().run()
