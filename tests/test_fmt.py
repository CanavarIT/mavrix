import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from mavrix.cli import main
from mavrix.fmt import FormatError, format_source
from mavrix.parser import parse
import ast

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def same_tree(a, b):
    return ast.dump(parse(a)) == ast.dump(parse(b))


class FormatterTests(unittest.TestCase):
    def test_spacing(self):
        out = format_source("set   x=1+2*3\nsay(x),-x,x**2\nset d={'a':1}\nset s=[1,2,3][1:2]\n")
        self.assertEqual(out, "set x = 1 + 2 * 3\nsay (x), -x, x ** 2\nset d = {'a': 1}\nset s = [1, 2, 3][1:2]\n")

    def test_keyword_arguments_and_defaults_are_tight(self):
        out = format_source("define f(a,b = 2,*r,**k)\ngive back a\nend\nsay f(1,key = 2)\n")
        self.assertIn("define f(a, b=2, *r, **k)", out)
        self.assertIn("say f(1, key=2)", out)

    def test_indentation_is_rebuilt(self):
        src = "if true then\nsay 1\n        if true then\n  say 2\nend\n     otherwise\nsay 3\nend\n"
        out = format_source(src)
        self.assertEqual(
            out,
            "if true then\n    say 1\n    if true then\n        say 2\n    end\notherwise\n    say 3\nend\n",
        )

    def test_comments_are_kept(self):
        src = "# top\nset x = 1   # why\nif x then\n# inside\nsay x\n    # closing note\n  end\n"
        out = format_source(src)
        self.assertIn("# top\n", out)
        self.assertIn("set x = 1  # why", out)
        self.assertIn("    # inside\n", out)
        self.assertIn("    # closing note\nend", out)

    def test_blank_lines(self):
        out = format_source("\n\n\nset a = 1\n\n\n\nset b = 2\nif a then\n\nsay 1\n\nend\n")
        self.assertEqual(out, "set a = 1\n\nset b = 2\nif a then\n    say 1\nend\n")

    def test_multiline_text_is_untouched(self):
        src = 'set t = """keep\n   this   """\nsay t\n'
        self.assertEqual(format_source(src), src)

    def test_multiline_brackets_keep_their_layout(self):
        src = "if true then\nset items = [1,\n     2,\n     3]\nend\n"
        out = format_source(src)
        self.assertIn("    set items = [1,\n         2,\n         3]\n", out)

    def test_variables_named_like_words(self):
        src = "count = 1\ncount += 1\nend = 2\nstep = 3\nsay count + end + step\n"
        self.assertEqual(format_source(src), src)

    def test_negative_numbers_and_phrases(self):
        out = format_source("count i from 10 to -2 step -3\nsay i\nend\nsay length of [1]\nsay 5 mod 3\n")
        self.assertIn("count i from 10 to -2 step -3", out)
        self.assertIn("say length of [1]", out)

    def test_idempotent_and_tree_preserving(self):
        nasty = "set   x=1+2*3\nif  x>3   and not(x<9)then   # c\nsay  \"big\"\notherwise\n say 'small'\nend\n"
        once = format_source(nasty)
        self.assertEqual(format_source(once), once)
        self.assertTrue(same_tree(nasty, once))

    def test_examples_stay_correct_and_stable(self):
        for f in sorted(EXAMPLES.rglob("*.mvx")):
            with self.subTest(example=f.name):
                src = f.read_text()
                out = format_source(src)
                self.assertTrue(same_tree(src, out))
                self.assertEqual(format_source(out), out)

    def test_refuses_programs_with_errors(self):
        with self.assertRaises(FormatError):
            format_source("if x then\n")

    def test_empty_and_comment_only(self):
        self.assertEqual(format_source(""), "")
        self.assertEqual(format_source("   # just a note  \n\n"), "# just a note\n")


class FmtCommandTests(unittest.TestCase):
    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_check_diff_and_write(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.mvx"
            f.write_text("set x=1\n")
            self.assertEqual(self.cli("fmt", "--check", str(f))[0], 1)
            self.assertIn("+set x = 1", self.cli("fmt", "--diff", str(f))[1])
            self.assertEqual(f.read_text(), "set x=1\n")  # --check / --diff change nothing
            self.assertEqual(self.cli("fmt", str(f))[0], 0)
            self.assertEqual(f.read_text(), "set x = 1\n")
            self.assertEqual(self.cli("fmt", "--check", d)[0], 0)  # folders work

    def test_errors_are_reported(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "bad.mvx"
            f.write_text("if x then\n")
            code, _, err = self.cli("fmt", str(f))
            self.assertEqual(code, 1)
            self.assertIn("cannot format", err)


if __name__ == "__main__":
    unittest.main()
