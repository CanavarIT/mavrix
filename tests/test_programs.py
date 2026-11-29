import os
import tempfile
import unittest
from pathlib import Path

from helpers import run
from mavrix import compile_source

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


class BehaviourTests(unittest.TestCase):
    def test_count_up_down_and_variable_step(self):
        self.assertEqual(run("count i from 1 to 4\nsay i\nend")[1].split(), ["1", "2", "3", "4"])
        self.assertEqual(run("count i from 3 to 1 step -1\nsay i\nend")[1].split(), ["3", "2", "1"])
        self.assertEqual(run("set s = 3\ncount i from 1 to 7 step s\nsay i\nend")[1].split(), ["1", "4", "7"])
        self.assertEqual(run("set s = -3\ncount i from 7 to 1 step s\nsay i\nend")[1].split(), ["7", "4", "1"])

    def test_loop_control(self):
        src = "count i from 1 to 5\nif i == 2 then\nskip\nend\nif i == 4 then\nstop loop\nend\nsay i\nend"
        self.assertEqual(run(src)[1].split(), ["1", "3"])

    def test_nested_functions_and_recursion(self):
        src = "define f(n)\nif n is at most 1 then\ngive back 1\nend\ngive back n * f(n - 1)\nend\nsay f(5)"
        self.assertEqual(run(src)[1].strip(), "120")

    def test_closures_and_global(self):
        src = "set n = 0\ndefine bump()\nglobal n\nchange n by 1\nend\nbump()\nbump()\nsay n"
        self.assertEqual(run(src)[1].strip(), "2")

    def test_ask_number(self):
        self.assertTrue(run('ask number a "?"\nsay a + 1', "41\n")[1].strip().endswith("42"))

    def test_swap_and_unpacking(self):
        self.assertEqual(run("set a, b = 1, 2\nset a, b = b, a\nsay a, b")[1].strip(), "2 1")
        self.assertEqual(run("set first, *rest = [1, 2, 3]\nsay rest")[1].strip(), "[2, 3]")

    def test_variables_named_like_commands(self):
        self.assertEqual(run("set count = 2\nset step = 3\nsay count + step")[1].strip(), "5")

    def test_mavrix_module_import(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "tools.mvx").write_text("define twice(n)\ngive back n * 2\nend\n")
            main = Path(d) / "main.mvx"
            main.write_text("use tools\nsay tools.twice(21)\n")
            from mavrix.runner import execute
            import contextlib, io
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = execute(main.read_text(), str(main))
            self.assertEqual((code, out.getvalue().strip()), (0, "42"))


class ExampleTests(unittest.TestCase):
    def test_every_example_compiles(self):
        files = sorted(EXAMPLES.rglob("*.mvx"))
        self.assertGreaterEqual(len(files), 10)
        for f in files:
            with self.subTest(example=f.name):
                compile_source(f.read_text(), str(f))

    def test_example_outputs(self):
        def out(name, stdin=""):
            return run((EXAMPLES / name).read_text(), stdin)[1]

        self.assertIn("FizzBuzz", out("fizzbuzz.mvx"))
        self.assertIn("squares: [1, 4, 9, 16, 25, 36]", out("comprehensions.mvx"))
        self.assertIn("6 ! = 720", out("recursion.mvx"))
        self.assertIn("Rex says Woof!", out("inheritance.mvx"))
        self.assertIn("the -> 3", out("word_counter.mvx"))
        self.assertIn("Hello, world!", out("hello.mvx", "Ada\n"))
        self.assertIn("Total: $2.69", out("shopping_list.mvx"))


if __name__ == "__main__":
    unittest.main()
