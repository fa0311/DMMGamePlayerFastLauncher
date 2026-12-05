import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from lib.operating_system import OperatingSystem, ShortcutCreateError
from lib.windows import Windows


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class TestWindows(unittest.TestCase):
    def setUp(self):
        self.system = Windows()

    def test_current(self):
        self.assertIsInstance(OperatingSystem.current(), Windows)

    def test_run(self):
        self.assertEqual(self.system.run(["echo", "test"]).communicate(), (b"test\r\n", b""))

    def test_protect(self):
        protected = self.system.protect(b"token")
        self.assertNotIn(b"token", protected)
        self.assertEqual(self.system.unprotect(protected), b"token")

    def test_shortcut_path(self):
        self.assertEqual(self.system.shortcut_path("game"), self.system.desktop().joinpath("game.lnk"))


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class TestShortcut(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.system = Windows()

    def read(self, source: Path, name: str) -> str:
        script = f'(New-Object -ComObject WScript.Shell).CreateShortcut("{source}").{name}'
        return subprocess.run(["powershell", "-Command", script], capture_output=True, text=True, check=True).stdout.strip()

    def test_create(self):
        source = self.directory.joinpath("game.lnk")
        self.system.create_shortcut_file(source, [sys.executable, "game", "--type", "game"], Path(sys.executable))
        self.assertEqual(Path(self.read(source, "TargetPath")), Path(sys.executable))
        self.assertEqual(self.read(source, "Arguments"), "game --type game")

    def test_replace(self):
        source = self.directory.joinpath("game.lnk")
        self.system.create_shortcut_file(source, [sys.executable, "old"], Path(sys.executable))
        self.system.create_shortcut_file(source, [sys.executable, "new"], Path(sys.executable))
        self.assertEqual(self.read(source, "Arguments"), "new")

    def test_directory_does_not_exist(self):
        source = self.directory.joinpath("missing", "game.lnk")
        with self.assertRaises(ShortcutCreateError) as e:
            self.system.create_shortcut_file(source, [sys.executable], Path(sys.executable))
        self.assertEqual(e.exception.source, source)


if __name__ == "__main__":
    unittest.main()
