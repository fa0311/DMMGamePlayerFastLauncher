import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dmmgameplayer.game_install import PrefixProgramRunner
from dmmgameplayer.wine import Proton, Wine
from lib.linux import Linux
from lib.operating_system import OperatingSystem


@unittest.skipUnless(sys.platform == "linux", "Linux only")
class TestLinux(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.system = Linux()

    def test_current(self):
        self.assertIsInstance(OperatingSystem.current(), Linux)

    def test_run(self):
        process = self.system.run(["sh", "-c", "echo out; echo err >&2"], cwd=self.directory)
        self.assertEqual(process.communicate(), (b"out\nerr\n", None))

    def test_no_elevation(self):
        self.assertFalse(self.system.uac)
        self.assertFalse(self.system.needs_elevation())

    def test_games_folder_is_the_one_of_the_cli(self):
        self.assertEqual(self.system.games_folder(), Path.home().joinpath("games"))

    def test_wine_folders(self):
        with mock.patch.dict(os.environ, {"WINEPREFIX": str(self.directory)}):
            self.assertEqual(self.system.dgp_program_folder(), self.directory.joinpath("drive_c", "Program Files", "DMMGamePlayer"))
            self.assertEqual(self.system.runtime(["wine"], None).user_profile().parent, self.directory.joinpath("drive_c", "users"))

    def test_runtime(self):
        self.assertTrue(self.system.proton)
        self.assertEqual(self.system.runtime(["wine"], None), Wine(["wine"]))
        self.assertEqual(self.system.runtime(["wine"], Path("proton")), Proton(Path("proton")))

    def test_program_runner(self):
        self.assertEqual(self.system.program_runner(["wine"]), PrefixProgramRunner(["wine"]))

    def test_create_shortcut(self):
        with mock.patch.object(Linux, "desktop", return_value=self.directory):
            self.system.create_shortcut("Game Title", ["python", "launcher.py", "game name"], self.directory.joinpath("game.exe"))
            path = self.system.shortcut_path("Game Title")
        self.assertEqual(path, self.directory.joinpath("Game Title.desktop"))
        entry = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(entry[0], "[Desktop Entry]")
        self.assertIn("Name=Game Title", entry)
        self.assertIn("Exec=python launcher.py 'game name'", entry)
        self.assertIn(f"Path={os.getcwd()}", entry)
        self.assertTrue(os.access(path, os.X_OK))


if __name__ == "__main__":
    unittest.main()
