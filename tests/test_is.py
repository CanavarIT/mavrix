import unittest

from mavrix.compiler import transpile


class IsMeansEqualsTests(unittest.TestCase):
    def test_is_compares_values(self):
        self.assertIn("x == 5", transpile("set x = 1\nsay x is 5\n"))
        self.assertIn("x != 5", transpile("set x = 1\nsay x is not 5\n"))

    def test_is_nothing_stays_identity(self):
        self.assertIn("x is None", transpile("set x = 1\nsay x is nothing\n"))
        self.assertIn("x is not None", transpile("set x = 1\nsay x is not nothing\n"))


if __name__ == "__main__":
    unittest.main()
