# How Mavrix works

Mavrix is a real compiler front-end with the classic stages. Each stage lives in one small file you can read in an afternoon.

```text
 source.mvx
     │
     ▼
 ┌─────────┐   lexer.py        text → tokens (with line/column), brackets matched,
 │  Lexer  │                   multi-line text and f-strings recognised
 └────┬────┘
      ▼
 ┌─────────┐   parser.py       recursive descent + precedence climbing
 │ Parser  │                   tokens → Python `ast` tree, one node per construct,
 └────┬────┘                   every node remembers its .mvx line/column
      ▼
 ┌─────────┐   checker.py      whole-program checks: unknown names (with
 │ Checker │                   "did you mean?"), shadowed built-ins (warnings)
 └────┬────┘
      ▼
 ┌─────────┐   compiler.py     `Compilation.python()`  → readable Python text
 │ Backend │                   `Compilation.code()`    → code object to run
 └────┬────┘
      ▼
  runner.py / repl.py / importer.py / cli.py
  fmt.py (formatter)  ·  lsp.py (language server)
```

## Design decisions

**Target the Python AST, not strings.** The parser builds `ast` nodes directly (like the Hy language does).
That gives correct parentheses and formatting for free (`ast.unparse`), and — because each node carries its
`.mvx` position — a runtime traceback from the generated code points at the *Mavrix* line. No source maps needed.

**Layout-insensitive.** Statements end at a newline, blocks end with `end`. Indentation never matters,
so a student's missing space can't break a program.

**Soft keywords.** Words like `count`, `step`, `end` or `set` only act as commands where a command can start
a line. `count = 0` and `end = len(text)` are ordinary assignments.

**Errors are a feature.** The parser never stops at the first problem: after an error it skips to the next line
and keeps going, so several mistakes are reported at once. Follow-up errors caused by an earlier one are
suppressed. Every error carries a caret position and (when possible) a hint.

**Plain Python output.** The generated code needs no Mavrix runtime. `mavrix build` gives a file that runs anywhere.
Mavrix modules (`use helpers` → `helpers.mvx`) are handled by an import hook only when running inside Mavrix.

## Where to add things

| I want to…                       | Edit                                                       |
|----------------------------------|------------------------------------------------------------|
| add a statement keyword          | `STATEMENT_WORDS` + a `st_<word>` method in `parser.py`    |
| add an operator / phrase         | `BIN_LEVELS` / `PHRASES` / `unary()` in `parser.py`        |
| add a compile-time check         | `checker.py`                                               |
| improve a runtime error message  | `_HINTS` in `runner.py`                                    |

Useful debugging commands: `mavrix tokens file.mvx`, `mavrix ast file.mvx`, `mavrix build file.mvx --print`.

## Formatter and language server

- `fmt.py` re-lays out a program from its token stream (comments kept). Before returning, it parses the result and
  requires the **same syntax tree** as the input; otherwise it falls back to indentation-only, and finally refuses.
- `lsp.py` speaks JSON-RPC over stdio by hand (about 300 lines, no dependencies). It reuses the compiler's
  diagnostics for squiggles and `fmt.py` for "format document".
