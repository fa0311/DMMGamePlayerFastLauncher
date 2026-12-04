import unittest

from lib.process_manager import run


class TestRun(unittest.TestCase):
    def test_run(self):
        value = run(["echo", "test"])
        data = value.communicate()
        self.assertEqual(data, (b"test\r\n", b""))


if __name__ == "__main__":
    unittest.main()
