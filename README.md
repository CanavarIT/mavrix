<div align="center">

<img src="https://raw.githubusercontent.com/CanavarIT/mavrix/main/assets/logo.png" alt="Mavrix logo" width="220" />

# Mavrix

**Readable code that becomes Python.**
A small, beginner-friendly language with a real compiler front-end — built for learning and teaching programming.

[![CI](https://img.shields.io/github/actions/workflow/status/CanavarIT/mavrix/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=tests)](https://github.com/CanavarIT/mavrix/actions)
[![License: MIT](https://img.shields.io/badge/license-MIT-d40000?style=for-the-badge)](https://github.com/CanavarIT/mavrix/tree/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PyPI](https://img.shields.io/pypi/v/mavrix?style=for-the-badge&logo=pypi&logoColor=white&color=d40000&cacheSeconds=3600)](https://pypi.org/project/mavrix/)
[![Downloads](https://img.shields.io/pypi/dm/mavrix?style=for-the-badge&color=000000)](https://pypi.org/project/mavrix/)
[![Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen?style=for-the-badge)](https://github.com/CanavarIT/mavrix/blob/main/pyproject.toml)

[![Stars](https://img.shields.io/github/stars/CanavarIT/mavrix?style=social)](https://github.com/CanavarIT/mavrix/stargazers)
[![Forks](https://img.shields.io/github/forks/CanavarIT/mavrix?style=social)](https://github.com/CanavarIT/mavrix/network/members)
[![Issues](https://img.shields.io/github/issues/CanavarIT/mavrix?style=flat-square&color=d40000)](https://github.com/CanavarIT/mavrix/issues)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen?style=flat-square)](https://github.com/CanavarIT/mavrix/blob/main/CONTRIBUTING.md)
[![Made for Education](https://img.shields.io/badge/made%20for-education-blue?style=flat-square&logo=bookstack&logoColor=white)](#-why-mavrix)

[Quick start](#-quick-start) ·
[Syntax](#-the-language-in-60-seconds) ·
[Examples](https://github.com/CanavarIT/mavrix/tree/main/examples/) ·
[Reference](https://github.com/CanavarIT/mavrix/blob/main/docs/SYNTAX.md) ·
[Architecture](https://github.com/CanavarIT/mavrix/blob/main/docs/ARCHITECTURE.md) ·
[Editors](https://github.com/CanavarIT/mavrix/blob/main/docs/EDITORS.md) ·
[Contributing](https://github.com/CanavarIT/mavrix/blob/main/CONTRIBUTING.md)

</div>

![Mavrix demo](https://raw.githubusercontent.com/CanavarIT/mavrix/main/assets/demo.gif)

---

## ✨ Why Mavrix?

Beginners trip over punctuation long before they understand ideas. Mavrix removes the noise:
no colons, no indentation traps, no brackets around `print`. You write sentences-like code,
Mavrix turns it into **clean, standard Python** — so students learn real concepts *and* can
peek at the Python it produces whenever they are ready.

| Mavrix | Python it becomes |
|---|---|
| `say "Hello"` | `print("Hello")` |
| `ask number age "Age? "` | `age = int(input("Age? "))` |
| `repeat 3 times` … `end` | `for _ in range(3):` |
| `count i from 1 to 10` … `end` | `for i in range(1, 10 + 1):` |
| `if x is at least 5 then` … `end` | `if x >= 5:` |
| `define add(a, b)` … `give back a + b` … `end` | `def add(a, b): return a + b` |

**Highlights**

- 🧒 **Easy to read, easy to teach** – blocks open with a word and close with `end`; no colons, no indentation traps.
- 🧠 **A real compiler pipeline** – lexer → recursive-descent parser → Python AST → checker → backend ([how it works](https://github.com/CanavarIT/mavrix/blob/main/docs/ARCHITECTURE.md)).
- 💬 **Excellent error messages** – source excerpt with a caret, hints, “did you mean…?”, several errors at once.
- 📍 **Runtime errors point at *your* `.mvx` line**, not at generated code.
- 🐍 **100 % Python underneath** – `use` any Python library; `mavrix build` gives plain Python with no runtime dependency.
- 🧩 **Modules** – `use helpers` imports `helpers.mvx`.
- 🔍 **Learning tools** – `mavrix repl`, `mavrix build --print`, `mavrix tokens`, `mavrix ast`.
- 🛠️ **Editor support** – live errors, formatting, completion and hover via a built-in language server ([setup](https://github.com/CanavarIT/mavrix/blob/main/docs/EDITORS.md)), plus `mavrix fmt`.
- 📦 **Zero dependencies**, Python 3.9+, tested on 3.9 – 3.13 in CI.

## 🚀 Quick start

```bash
pip install mavrix
```

Prefer an isolated command-line tool? `pipx install mavrix` works too. Check it:

```bash
mavrix version
```

<details>
<summary>Install from source (for contributors)</summary>

```bash
git clone https://github.com/CanavarIT/mavrix.git
cd mavrix
pip install -e .
```

</details>

Create `hello.mvx`:

```text
ask name "What is your name? "
say "Hello,", name + "!"
```

Run it:

```bash
mavrix run hello.mvx
```

See the Python it generates:

```bash
mavrix build hello.mvx --print
```

### Commands

| Command | What it does |
|---|---|
| `mavrix run file.mvx` | Run a program (`--debug` also shows the Python traceback) |
| `mavrix repl` (or just `mavrix`) | Interactive prompt with multi-line blocks |
| `mavrix build file.mvx [-o out.py] [--print]` | Translate to a Python file (or print it) |
| `mavrix check file.mvx …` | Find mistakes without running |
| `mavrix fmt file.mvx …` | Format code in the standard style (`--check`, `--diff`) |
| `mavrix lsp` | Language server for editors ([setup](https://github.com/CanavarIT/mavrix/blob/main/docs/EDITORS.md)) |
| `mavrix tokens file.mvx` · `mavrix ast file.mvx` | Show the tokens / syntax tree |
| `mavrix version` | Show the version |

No install? Run from the source folder: `PYTHONPATH=src python -m mavrix run examples/hello.mvx`

## 📖 The language in 60 seconds

```text
# This is a comment

# --- variables ---
set name = "Ada"
set score = 10
change score by 5                 # score += 5   (also: increase, decrease, multiply, divide)
set a, b = 1, 2

# --- input & output ---
say "Hi", name, f"- score is {score}"
ask city "Where do you live? "
ask number age "How old are you? "      # also: ask decimal price "..."

# --- decisions ---
if age is less than 13 then
    say "Kid"
otherwise if age is at least 65 then
    say "Senior"
otherwise
    say "Adult"
end

if basket contains "milk" and not (age is at most 3) then
    say "Shopping time"
end

# --- loops ---
repeat 3 times
    say "Hip hip hooray!"
end

count i from 1 to 5                    # 1 2 3 4 5  (last number included!)
    say i
end

for each fruit in ["apple", "pear"]
    say fruit
end

while score is greater than 0
    decrease score by 5
end

# --- lists, dictionaries, comprehensions ---
set squares = [n * n for each n in range(1, 6) if n mod 2 == 1]
set ages = {"Ada": 36, "Linus": 28}
say length of squares, ages["Ada"]

# --- functions & classes ---
define square(x)
    give back x * x
end

class Dog(Animal)
    define speak(self)
        give back self.name + " says Woof!"
    end
end

# --- errors ---
try
    say 10 / 0
on error ZeroDivisionError as problem
    say "Oops:", problem
always
    say "Finished"
end

# --- modules ---
use math
use helpers                      # loads helpers.mvx next to this file
```

Values: `true`, `false`, `nothing`, numbers, `"text"`, `"""multi-line text"""`, `[lists]`, `{dictionaries}`.
Everything else inside an expression is normal Python (`len(x)`, `x.append(1)`, `a + b`, `and`, `or`, `not` …).

➡️ Complete reference: **[docs/SYNTAX.md](https://github.com/CanavarIT/mavrix/blob/main/docs/SYNTAX.md)**

## 🧪 Examples

| File | Shows |
|---|---|
| [`hello.mvx`](https://github.com/CanavarIT/mavrix/blob/main/examples/hello.mvx) | Input and output |
| [`fizzbuzz.mvx`](https://github.com/CanavarIT/mavrix/blob/main/examples/fizzbuzz.mvx) | Loops and decisions |
| [`shopping_list.mvx`](https://github.com/CanavarIT/mavrix/blob/main/examples/shopping_list.mvx) | Lists and totals |
| [`functions.mvx`](https://github.com/CanavarIT/mavrix/blob/main/examples/functions.mvx) | Functions |
| [`recursion.mvx`](https://github.com/CanavarIT/mavrix/blob/main/examples/recursion.mvx) | Functions calling themselves |
| [`comprehensions.mvx`](https://github.com/CanavarIT/mavrix/blob/main/examples/comprehensions.mvx) | Building lists and dictionaries |
| [`word_counter.mvx`](https://github.com/CanavarIT/mavrix/blob/main/examples/word_counter.mvx) | Dictionaries and `contains` |
| [`classes.mvx`](https://github.com/CanavarIT/mavrix/blob/main/examples/classes.mvx) · [`inheritance.mvx`](https://github.com/CanavarIT/mavrix/blob/main/examples/inheritance.mvx) | Classes |
| [`safe_division.mvx`](https://github.com/CanavarIT/mavrix/blob/main/examples/safe_division.mvx) · [`calculator.mvx`](https://github.com/CanavarIT/mavrix/blob/main/examples/calculator.mvx) | Error handling |
| [`guess_the_number.mvx`](https://github.com/CanavarIT/mavrix/blob/main/examples/guess_the_number.mvx) | A tiny game |
| [`modules/`](https://github.com/CanavarIT/mavrix/tree/main/examples/modules) | Using your own `.mvx` modules |

## 💬 Friendly errors

Mistakes are reported with the exact spot, a hint, and a suggested fix:

```text
error: Expected 'then' or the end of the line, but found 'thn'
 --> demo.mvx:2:23
  |
2 | if age is at least 18 thn
  |                       ^^^
  = hint: Did you mean 'then'?
```

Runtime problems point at your line too:

```text
error: ZeroDivisionError: division by zero
 --> demo.mvx:3:15
  |
3 |     give back a / 0
  |               ^^^^^
  = hint: You can't divide by zero. Check the number you are dividing by.
```

## ⚙️ How it works

```text
 .mvx ──► Lexer ──► Parser ──► Checker ──► Backend ──► run / save .py
          tokens    Python AST  names &     ast.unparse   (runtime errors map
          + positions (+ .mvx    context     / compile()    back to .mvx lines)
                      positions)
```

The parser builds the Python `ast` directly, so formatting is always correct and every node remembers where
it came from in your `.mvx` file. Read [docs/ARCHITECTURE.md](https://github.com/CanavarIT/mavrix/blob/main/docs/ARCHITECTURE.md) — each stage is one short file.

## 🗺️ Roadmap

- [x] Real lexer + parser + AST backend
- [x] Friendly diagnostics, REPL, `.mvx` modules
- [x] VS Code highlighting, `mavrix fmt`, language server
- [ ] `lambda`-style inline functions, `yield`, decorators
- [ ] `mavrix new` project scaffolding

## 🤝 Contributing

Ideas, bug reports and classroom feedback are very welcome! Read
[CONTRIBUTING.md](https://github.com/CanavarIT/mavrix/blob/main/CONTRIBUTING.md) and our [Code of Conduct](https://github.com/CanavarIT/mavrix/blob/main/CODE_OF_CONDUCT.md).

```bash
python -m unittest discover -s tests -v
```

## 📄 License

Released under the [MIT License](https://github.com/CanavarIT/mavrix/tree/main/LICENSE).

<div align="center">
<sub>Made with ❤️ for people who are writing their very first program.</sub>
</div>
