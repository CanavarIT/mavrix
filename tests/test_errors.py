import unittest

from helpers import errors, run


def first(src):
    return errors(src)[0]


class SyntaxErrorTests(unittest.TestCase):
    def test_unclosed_block_points_at_opener(self):
        e = first("set a = 1\nif a then\nsay 1")
        self.assertEqual((e.line, e.col), (2, 0))
        self.assertTrue(e.incomplete)
        self.assertIn("never closed", e.message)

    def test_stray_end(self):
        self.assertIn("nothing to belong to", first("end").message)

    def test_wrong_end_word(self):
        e = first("repeat 2 times\nsay 1\nend if")
        self.assertIn("does not match", e.message)
        self.assertEqual(e.line, 3)

    def test_typo_in_then_gets_suggestion(self):
        e = first("set a = 1\nif a thn\nend")
        self.assertIn("then", e.hint)

    def test_single_equals_in_condition(self):
        e = first("set a = 1\nif a = 2 then\nend")
        self.assertIn("==", e.hint)

    def test_unknown_command_suggests_say(self):
        self.assertIn("say", first('sya "x"').hint)

    def test_python_words_are_translated(self):
        self.assertIn("give back", first("set a = 1\nreturn a").message)
        self.assertIn("define", first("def f():\nend").message)
        self.assertIn("true", first("set a = True").message)

    def test_colon_hint(self):
        self.assertIn("':'", first("set a = 1\nif a:\nend").hint)

    def test_define_needs_parentheses(self):
        self.assertIn("parentheses", first("define hello\nend").message)

    def test_default_param_order(self):
        self.assertIn("default", first("define f(a = 1, b)\nend").message)

    def test_duplicate_param(self):
        self.assertIn("twice", first("define f(a, a)\nend").message)

    def test_context_errors(self):
        self.assertIn("inside a loop", first("stop loop").message)
        self.assertIn("inside a loop", first("skip").message)
        self.assertIn("define", first("give back 1").message)
        self.assertIn("on error", first("fail").message)

    def test_try_needs_a_handler(self):
        self.assertIn("on error", first("try\nsay 1\nend").message)

    def test_otherwise_in_wrong_place(self):
        self.assertTrue(errors("repeat 2 times\notherwise\nend"))

    def test_bad_assignment_target(self):
        self.assertIn("can't put a value", first("5 = 3").message)

    def test_several_errors_are_reported_together(self):
        errs = errors('sya "a"\nset x = 1\nsay 1 +\nsya "b"')
        self.assertGreaterEqual(len(errs), 3)
        self.assertEqual([e.line for e in errs], sorted(e.line for e in errs))

    def test_no_cascade_after_first_error(self):
        errs = errors("if x = 1 then\nsay 1\nend\nend")
        self.assertEqual(len(errs), 1)

    def test_message_positions_cover_the_token(self):
        e = first("set a = 1\nif a thn\nend")
        self.assertEqual((e.line, e.col, e.end_col), (2, 5, 8))


class NameCheckTests(unittest.TestCase):
    def test_unknown_name_with_suggestion(self):
        e = first("set total = 0\nsay totl")
        self.assertIn("not defined", e.message)
        self.assertIn("total", e.hint)

    def test_names_defined_later_in_functions_are_fine(self):
        run_ok = run("define f()\ngive back LIMIT\nend\nset LIMIT = 3\nsay f()")
        self.assertEqual(run_ok[1].strip(), "3")

    def test_statement_word_in_expression(self):
        self.assertIn("command", first("set a = say").hint)

    def test_star_import_disables_name_check(self):
        self.assertEqual(run("use * from math\nsay floor(2.5)")[1].strip(), "2")

    def test_shadowing_builtin_is_only_a_warning(self):
        code, out, err = run("set list = [1]\nsay list")
        self.assertEqual(code, 0)
        self.assertIn("warning", err)


class RuntimeErrorTests(unittest.TestCase):
    def test_runtime_error_points_at_mavrix_line(self):
        code, _, err = run('say "a"\ndefine f(x)\n    give back x / 0\nend\nsay f(1)')
        self.assertEqual(code, 1)
        self.assertIn("test.mvx:3", err)
        self.assertIn("zero", err)

    def test_type_error_hint(self):
        code, _, err = run('set age = 3\nsay "Age: " + age')
        self.assertIn("str(", err)

    def test_input_eof_is_explained(self):
        self.assertIn("input", run('ask name "?"')[2])

    def test_try_on_error_always(self):
        _, out, _ = run('try\nsay 1 / 0\non error as e\nsay "caught"\nalways\nsay "done"\nend')
        self.assertEqual(out.split("\n")[:2], ["caught", "done"])


if __name__ == "__main__":
    unittest.main()
