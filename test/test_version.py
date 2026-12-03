import unittest

from lib.version import Version


class TestVersion(unittest.TestCase):
    def test_compare(self):
        self.assertLess(Version("v6.9.0"), Version("v6.10.0"))
        self.assertGreater(Version("v7.0.0"), Version("v6.10.10"))
        self.assertEqual(Version("v6.3.5"), Version("v6.3.5"))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            Version("6.3.5")


if __name__ == "__main__":
    unittest.main()
