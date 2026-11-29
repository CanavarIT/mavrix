# Changelog

All notable changes to this project are documented here.
Format based on [Keep a Changelog](https://keepachangelog.com/), versioning follows [SemVer](https://semver.org/).

## [0.3.0] - 2026-11-29
First public release.

### Added
- Compiler front-end: lexer → recursive-descent parser → Python AST → checker → backend (`ast.unparse`).
- Statements: `say`, `ask`, `set`, `change/increase/decrease/multiply/divide`, `if/otherwise`, `while`, `repeat`,
  `count` (with `step`), `for each`, `define/give back`, `class`, `try/on error/always`, `with`, `use`, `fail`,
  `ensure`, `delete`, `global`, `nonlocal`, default/star parameters.
- Multi-line text (`"""..."""`), f-strings, comprehensions, slices, tuples/unpacking, sets, chained comparisons.
- Expression words: `contains`, `does not contain`, `length of`, `mod`, `is at least/at most/greater than/...`.
- `is` / `is not` compare values (identity only with `nothing`).
- Optional block labels (`end if`, `end repeat`, …), checked for mismatches.
- Compile-time checks: unknown names, misplaced statements, Python-only words, built-in shadowing warnings.
- Error messages with a source excerpt, caret, hints and "did you mean?"; runtime errors point at the `.mvx` line.
- Importing other `.mvx` files with `use`.
- CLI: `run` (`--debug`), `build`, `check`, `repl`, `fmt`, `lsp`, `tokens`, `ast`, `version`.
- Formatter `mavrix fmt` (`--check`, `--diff`, `--stdout`, folders); keeps comments and the syntax tree.
- Dependency-free language server: errors, formatting, completion, hover help, document outline.
- VS Code extension (highlighting and language server); setup guides for other editors in `docs/EDITORS.md`.
- Documentation, examples, tests, CI and a Trusted-Publishing workflow for PyPI.
