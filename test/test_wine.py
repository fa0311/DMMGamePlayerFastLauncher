import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lib.wine import DrmAuthToken, Proton, Wine, WinePrefix


class TestWinePrefix(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        for name in ("WINEPREFIX", "STEAM_COMPAT_DATA_PATH"):
            os.environ.pop(name, None)

    def test_wine_default(self):
        self.assertEqual(WinePrefix.of_wine().path, Path.home().joinpath(".wine"))

    def test_wine_environment_variable(self):
        os.environ["WINEPREFIX"] = "prefix"
        self.assertEqual(WinePrefix.of_wine().program_files(), Path("prefix", "drive_c", "Program Files"))

    def test_wine_runs_the_programs_as_the_user(self):
        os.environ["WINEPREFIX"] = "prefix"
        with mock.patch("getpass.getuser", return_value="me"):
            self.assertEqual(Wine(["wine"]).user_profile(), Path("prefix", "drive_c", "users", "me"))

    def test_proton_default(self):
        self.assertEqual(WinePrefix.of_proton().path, Path.home().joinpath(".dmmgameplayerfastlauncher", "proton", "pfx"))

    def test_proton_keeps_the_prefix_in_its_data_path(self):
        os.environ |= {"STEAM_COMPAT_DATA_PATH": "data", "WINEPREFIX": "prefix"}
        self.assertEqual(Proton(Path("proton")).user_profile(), Path("data", "pfx", "drive_c", "users", "steamuser"))


class TestRuntime(unittest.TestCase):
    def test_wine_starts_the_programs_through_the_launch_prefix(self):
        self.assertEqual(Wine(["gamemoderun", "wine"]).command(), ["gamemoderun", "wine"])

    def test_proton_starts_the_programs_through_its_script(self):
        folder = Path("/opt/proton").resolve()
        self.assertEqual(Proton(folder).command(), [str(Proton.SCRIPT), str(folder)])
        self.assertTrue(os.access(Proton.SCRIPT, os.X_OK))
        self.assertTrue(Proton.SCRIPT.with_name("launch.cmd").exists())

    def test_proton_is_found_from_the_folder_of_a_game(self):
        here = Path.cwd()
        relative, home = Proton.of(Path("proton")), Proton.of(Path("~/proton"))
        # Windows does not remove the folder a process is in, so the folder is left before it is removed
        game = tempfile.TemporaryDirectory()
        self.addCleanup(game.cleanup)
        self.addCleanup(os.chdir, here)
        os.chdir(game.name)
        self.assertEqual(relative.command()[1], str(here.joinpath("proton")))
        self.assertEqual(home.command()[1], str(Path.home().joinpath("proton")))


class TestDrmAuthToken(unittest.TestCase):
    def test_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            DrmAuthToken.write(Path(tmp), "game", "token")
            # The file is named after the product ID in Base64
            self.assertEqual(Path(tmp, ".DMMGamePlayer", "Z2FtZQ==").read_text(), "token")


if __name__ == "__main__":
    unittest.main()
