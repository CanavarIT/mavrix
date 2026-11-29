# Contributing to Mavrix

Thank you for helping make programming friendlier! 💛

## Ground rules
1. **Readability first.** A new feature must be understandable by a beginner without explanation.
2. **One obvious Python result.** Each Mavrix statement should map to one clear Python construct.
3. **Helpful errors.** Bad input should produce a message that says what is wrong *and* how to fix it.

## Setup
```bash
git clone https://github.com/CanavarIT/mavrix.git
cd mavrix
pip install -e .
python -m unittest discover -s tests -v
```

## Adding syntax
1. In `src/mavrix/parser.py`, add the word to `STATEMENT_WORDS` and write an `st_<word>` method
   (operators and phrases live in `BIN_LEVELS`, `PHRASES` and `unary()`).
2. Add tests in `tests/` (both the happy path and an error case).
3. Document it in `docs/SYNTAX.md` and add a line to `CHANGELOG.md`.

## Pull requests
- Keep PRs focused and small.
- Make sure all tests pass.
- Describe *why* the change helps learners.

By contributing you agree your work is released under the [MIT License](LICENSE).
