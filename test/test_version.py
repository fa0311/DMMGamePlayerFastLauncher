import unittest

from lib.version import Version


class TestVersion(unittest.TestCase):
    def test_compare(self):
        self.assertLess(Version.parse("v6.9.0"), Version.parse("v6.10.0"))
        self.assertGreater(Version.parse("v7.0.0"), Version.parse("v6.10.10"))
        self.assertEqual(Version.parse("v6.3.5"), Version(6, 3, 5))

    def test_str(self):
        self.assertEqual(str(Version.parse("v6.3.5")), "v6.3.5")

    def test_invalid(self):
        with self.assertRaises(ValueError):
            Version.parse("6.3.5")


if __name__ == "__main__":
    unittest.main()
