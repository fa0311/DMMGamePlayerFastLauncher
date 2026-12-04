import sys
import unittest

from lib.process_manager import ProcessManager


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class TestProcessManager(unittest.TestCase):
    def test_run(self):
        value = ProcessManager.run(["echo", "test"])
        data = value.communicate()
        self.assertEqual(data, (b"test\r\n", b""))


if __name__ == "__main__":
    unittest.main()
