import unittest

from helpers import py


class CodegenTests(unittest.TestCase):
    def test_say_ask_set(self):
        self.assertEqual(py('say "hi", 3'), "print('hi', 3)")
        self.assertEqual(py('ask name "Name? "'), "name = input('Name? ')")
        self.assertEqual(py("ask number n"), "n = int(input())")
        self.assertEqual(py("ask decimal x"), "x = float(input())")
        self.assertEqual(py("set x = 1\nset y to 2"), "x = 1\ny = 2")

    def test_changes(self):
        src = "set x = 1\nchange x by 2\nincrease x by 1\ndecrease x by 1\nmultiply x by 3\ndivide x by 2"
        self.assertEqual(py(src).splitlines()[1:], ["x += 2", "x += 1", "x -= 1", "x *= 3", "x /= 2"])

    def test_plain_python_style_assignment_works(self):
        out = py("a = 1\nb = a\na += 2\na, b = b, a")
        # Python 3.9 and 3.10 write the target as "(a, b)", newer versions as "a, b".
        self.assertEqual(out.replace("(a, b) =", "a, b ="), "a = 1\nb = a\na += 2\na, b = (b, a)")

    def test_if_chain(self):
        out = py("set a = 1\nif a == 1 then\nsay 1\notherwise if a == 2 then\nsay 2\nelse\nsay 3\nend")
        self.assertIn("elif a == 2:", out)
        self.assertIn("else:", out)

    def test_loops(self):
        self.assertIn("for _ in range(3):", py("repeat 3 times\nsay 1\nend"))
        self.assertIn("while True:", py("repeat forever\nstop loop\nend"))
        self.assertIn("for x in [1, 2]:", py("for each x in [1, 2]\nsay x\nend"))
        self.assertRegex(py("for each k, v in {}.items()\nsay k\nend"),
                         r"for \(?k, v\)? in \{\}\.items\(\):")

    def test_count_is_inclusive(self):
        self.assertIn("range(1, 11)", py("count i from 1 to 10\nsay i\nend"))
        self.assertIn("range(10, -1, -2)", py("count i from 10 to 0 step -2\nsay i\nend"))
        self.assertIn("range(0, 11, 5)", py("count i from 0 to 10 step 5\nsay i\nend"))

    def test_count_with_variable_step_decides_at_runtime(self):
        self.assertIn("1 if s > 0 else -1", py("set s = 2\ncount i from 1 to 9 step s\nsay i\nend"))

    def test_functions_defaults_varargs(self):
        out = py("define f(a, b = 2, *rest, key = 1, **extra)\ngive back a\nend")
        self.assertIn("def f(a, b=2, *rest, key=1, **extra):", out)

    def test_class_with_base(self):
        self.assertIn("class B(A):", py("class A\nend\nclass B(A)\nend"))

    def test_try_variants(self):
        out = py("try\nsay 1\non error ValueError, TypeError as e\nsay e\non error\nsay 2\nalways\nsay 3\nend")
        self.assertIn("except (ValueError, TypeError) as e:", out)
        self.assertIn("except Exception:", out)
        self.assertIn("finally:", out)

    def test_fail_forms(self):
        self.assertIn("raise Exception('boom')", py('fail "boom"'))
        self.assertIn("raise ValueError('boom')", py('fail ValueError("boom")'))
        self.assertIn("raise Exception(msg)", py('set msg = "x"\nfail msg'))

    def test_imports(self):
        self.assertEqual(py("use math, os as o"), "import math, os as o")
        self.assertEqual(py("use sqrt, pi from math"), "from math import sqrt, pi")
        self.assertEqual(py("use * from math"), "from math import *")

    def test_with_ensure_delete_global(self):
        out = py('set d = {}\nensure 1 == 1, "ok"\ndelete d\nwith open("f") as f\ndo nothing\nend')
        self.assertIn("assert 1 == 1, 'ok'", out)
        self.assertIn("del d", out)
        self.assertIn("with open('f') as f:", out)

    def test_empty_blocks_get_pass(self):
        self.assertIn("pass", py("set x = 1\nif x then\nend"))

    def test_end_may_name_its_block(self):
        py("repeat 2 times\nsay 1\nend repeat\nset x = 1\nif x then\nsay 2\nend if")

    def test_variables_named_like_words_are_fine(self):
        self.assertEqual(py("count = 5\ncount += 1\nend = 3\nstep = 2"), "count = 5\ncount += 1\nend = 3\nstep = 2")


class ExpressionTests(unittest.TestCase):
    def test_literals(self):
        self.assertEqual(py("set a = true and not false\nset b = nothing"), "a = True and (not False)\nb = None")

    def test_phrases(self):
        self.assertIn("x >= 3", py("set x = 1\nif x is at least 3 then\nend"))
        self.assertIn("x <= 3", py("set x = 1\nif x is at most 3 then\nend"))
        self.assertIn("x > 3", py("set x = 1\nif x is greater than 3 then\nend"))
        self.assertIn("x < 3", py("set x = 1\nif x is less than 3 then\nend"))
        self.assertIn("x == 3", py("set x = 1\nif x is equal to 3 then\nend"))
        self.assertIn("x != 3", py("set x = 1\nif x is not equal to 3 then\nend"))
        self.assertIn("x is not None", py("set x = 1\nif x is not nothing then\nend"))

    def test_contains_length_mod(self):
        self.assertEqual(py('set a = [1]\nset b = 1 in a'), "a = [1]\nb = 1 in a")
        self.assertEqual(py('set a = [1]\nset b = a contains 1'), "a = [1]\nb = 1 in a")
        self.assertEqual(py('set a = [1]\nset b = a does not contain 2'), "a = [1]\nb = 2 not in a")
        self.assertEqual(py("set a = [1]\nset n = length of a + 1"), "a = [1]\nn = len(a) + 1")
        self.assertEqual(py("set r = 7 mod 3"), "r = 7 % 3")

    def test_precedence(self):
        self.assertEqual(py("set r = 1 + 2 * 3 ** 2"), "r = 1 + 2 * 3 ** 2")
        self.assertEqual(py("set r = (1 + 2) * 3"), "r = (1 + 2) * 3")
        self.assertEqual(py("set r = -2 ** 2"), "r = -2 ** 2")

    def test_ternary(self):
        self.assertEqual(py('set a = "y" if true else "n"'), "a = 'y' if True else 'n'")
        self.assertEqual(py('set a = "y" if true otherwise "n"'), "a = 'y' if True else 'n'")

    def test_postfix(self):
        src = "set a = [[1, 2], [3]]\nset b = a[0][1:]\nset c = a[::2]\nset d = {'k': 1}['k']"
        self.assertIn("b = a[0][1:]", py(src))
        self.assertIn("c = a[::2]", py(src))

    def test_comprehensions(self):
        self.assertEqual(py("set a = [x for each x in [1] if x > 0]"), "a = [x for x in [1] if x > 0]")
        self.assertEqual(py("set a = {x: x for each x in [1]}"), "a = {x: x for x in [1]}")
        self.assertEqual(py("set a = sum(x for each x in [1])"), "a = sum((x for x in [1]))")

    def test_text_untouched(self):
        self.assertEqual(py('say "true is at least nothing"'), "print('true is at least nothing')")

    def test_multiline_text_and_fstring(self):
        self.assertEqual(py('set n = 1\nsay f"n={n}"'), "n = 1\nprint(f'n={n}')")
        self.assertIn("line1\\nline2", py('set t = """line1\nline2"""'))

    def test_calls_with_keywords_and_star(self):
        self.assertEqual(py('set f = print\nf(1, *[2], end="")'), "f = print\nf(1, *[2], end='')")


if __name__ == "__main__":
    unittest.main()
