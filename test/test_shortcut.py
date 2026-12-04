import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from lib.process_manager import Shortcut, ShortcutCreateError


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class TestShortcut(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def read(self, source: Path, name: str) -> str:
        script = f'(New-Object -ComObject WScript.Shell).CreateShortcut("{source}").{name}'
        return subprocess.run(["powershell", "-Command", script], capture_output=True, text=True, check=True).stdout.strip()

    def test_create(self):
        source = self.directory.joinpath("game.lnk")
        Shortcut.create(source=source, target=Path(sys.executable), args=["game", "--type", "game"], icon=Path(sys.executable))
        self.assertEqual(Path(self.read(source, "TargetPath")), Path(sys.executable))
        self.assertEqual(self.read(source, "Arguments"), "game --type game")

    def test_replace(self):
        source = self.directory.joinpath("game.lnk")
        Shortcut.create(source=source, target=Path(sys.executable), args=["old"], icon=Path(sys.executable))
        Shortcut.create(source=source, target=Path(sys.executable), args=["new"], icon=Path(sys.executable))
        self.assertEqual(self.read(source, "Arguments"), "new")

    def test_directory_does_not_exist(self):
        source = self.directory.joinpath("missing", "game.lnk")
        with self.assertRaises(ShortcutCreateError) as e:
            Shortcut.create(source=source, target=Path(sys.executable), args=[], icon=Path(sys.executable))
        self.assertEqual(e.exception.source, source)


if __name__ == "__main__":
    unittest.main()
