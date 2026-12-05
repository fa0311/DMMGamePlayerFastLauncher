import sys
import time
import unittest

from lib.windows import Schtasks, Windows
from static.config import DataPathConfig


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class TestSchtasks(unittest.TestCase):
    """Requires administrator privileges (GitHub Actions runners have them)."""

    def register(self, name: str) -> str:
        DataPathConfig.SCHTASKS.mkdir(parents=True, exist_ok=True)
        task = Schtasks(name)
        registered = Windows().schtasks.parent.joinpath("Tasks", task.name.lstrip("\\"))
        task.set()
        try:
            for _ in range(30):
                if registered.exists():
                    break
                time.sleep(1)
            return registered.read_text(encoding="utf-16")
        finally:
            task.delete()
            DataPathConfig.SCHTASKS.joinpath(task.file).with_suffix(".xml").unlink()

    # Run from source, the arguments begin with the script of the launcher
    def test_non_ascii_name(self):
        self.assertIn(" 学マス --type game</Arguments>", self.register("学マス"))

    def test_special_characters(self):
        self.assertIn(" b&amp;c --type game</Arguments>", self.register("b&c"))


if __name__ == "__main__":
    unittest.main()
