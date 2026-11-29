import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from mavrix.cli import main
from mavrix.repl import run_source


def cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(args))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.file = Path(self.dir.name) / "a.mvx"
        self.file.write_text('say "hi"\n')

    def tearDown(self):
        self.dir.cleanup()

    def test_version(self):
        self.assertEqual(cli("version")[1].split()[0], "mavrix")

    def test_run(self):
        self.assertEqual(cli("run", str(self.file))[:2], (0, "hi\n"))

    def test_build_print_and_file(self):
        code, out, _ = cli("build", str(self.file), "--print")
        self.assertIn("print('hi')", out)
        cli("build", str(self.file))
        self.assertIn("print('hi')", self.file.with_suffix(".py").read_text())

    def test_check_reports_errors_with_exit_code(self):
        bad = Path(self.dir.name) / "bad.mvx"
        bad.write_text("if x then\n")
        code, _, err = cli("check", str(bad))
        self.assertEqual(code, 1)
        self.assertIn("bad.mvx:1", err)

    def test_tokens_and_ast(self):
        self.assertIn("NAME('say')", cli("tokens", str(self.file))[1])
        self.assertIn("Module(", cli("ast", str(self.file))[1])

    def test_missing_file(self):
        self.assertEqual(cli("run", "/nope.mvx")[0], 2)


class ReplTests(unittest.TestCase):
    def test_incomplete_block_asks_for_more(self):
        self.assertFalse(run_source("if true then", {}))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(run_source("if true then\nsay 1\nend", {}))

    def test_state_is_kept_between_entries(self):
        scope = {}
        run_source("set x = 4", scope)
        run_source("define sq(n)\ngive back n * n\nend", scope)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            run_source("sq(x)", scope)
        self.assertEqual(out.getvalue().strip(), "16")


if __name__ == "__main__":
    unittest.main()
