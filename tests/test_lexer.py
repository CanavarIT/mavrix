import unittest

from mavrix.diagnostics import MavrixError
from mavrix.lexer import NAME, NEWLINE, NUMBER, OP, STRING, tokenize


def kinds(src):
    return [(t.kind, t.value) for t in tokenize(src) if t.kind != "EOF"]


class LexerTests(unittest.TestCase):
    def test_basic_tokens(self):
        self.assertEqual(
            kinds('set x = 3.5'),
            [(NAME, "set"), (NAME, "x"), (OP, "="), (NUMBER, "3.5"), (NEWLINE, "\n")],
        )

    def test_comment_is_dropped_but_hash_in_text_is_kept(self):
        toks = kinds('say "a # b" # note')
        self.assertIn((STRING, '"a # b"'), toks)
        self.assertNotIn("note", [v for _, v in toks])

    def test_newline_ignored_inside_brackets(self):
        toks = kinds("x = [1,\n 2,\n 3]\n")
        self.assertEqual([k for k, _ in toks].count(NEWLINE), 1)

    def test_triple_quoted_text_spans_lines(self):
        toks = tokenize('x = """a\nb"""\ny = 1\n')
        strings = [t for t in toks if t.kind == STRING]
        self.assertEqual((strings[0].line, strings[0].end_line), (1, 2))
        self.assertEqual([t for t in toks if t.value == "y"][0].line, 3)

    def test_string_prefixes(self):
        self.assertEqual(kinds('f"a{b}"')[0], (STRING, 'f"a{b}"'))

    def test_numbers(self):
        for text in ["1_000", "0xFF", "1e3", ".5", "2j"]:
            self.assertEqual(kinds(text)[0], (NUMBER, text))

    def test_positions_are_one_based_lines_zero_based_cols(self):
        t = tokenize("a\n  bb")[2]
        self.assertEqual((t.value, t.line, t.col), ("bb", 2, 2))

    def test_errors(self):
        for src in ['say "oops', "say (1", "say 1)", "x = 5 $", "x = 3abc", "say 1; say 2"]:
            with self.assertRaises(MavrixError, msg=src):
                tokenize(src)


if __name__ == "__main__":
    unittest.main()
