import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lib.wine import DrmAuthToken, WinePrefix


class TestWinePrefix(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        for name in ("WINEPREFIX", "DGP_PROTON", "STEAM_COMPAT_DATA_PATH"):
            os.environ.pop(name, None)

    def test_default(self):
        self.assertEqual(WinePrefix.current().path, Path.home().joinpath(".wine"))

    def test_environment_variable(self):
        os.environ["WINEPREFIX"] = "prefix"
        self.assertEqual(WinePrefix.current().program_files(), Path("prefix", "drive_c", "Program Files"))

    def test_wine_runs_the_programs_as_the_user(self):
        os.environ["WINEPREFIX"] = "prefix"
        with mock.patch("getpass.getuser", return_value="me"):
            self.assertEqual(WinePrefix.current().user_profile(), Path("prefix", "drive_c", "users", "me"))

    def test_proton_default(self):
        os.environ["DGP_PROTON"] = "proton"
        self.assertEqual(WinePrefix.current().path, Path.home().joinpath(".dmmgameplayerfastlauncher", "proton", "pfx"))

    def test_proton_keeps_the_prefix_in_its_data_path(self):
        os.environ |= {"DGP_PROTON": "proton", "STEAM_COMPAT_DATA_PATH": "data", "WINEPREFIX": "prefix"}
        self.assertEqual(WinePrefix.current().user_profile(), Path("data", "pfx", "drive_c", "users", "steamuser"))


class TestDrmAuthToken(unittest.TestCase):
    def test_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            DrmAuthToken.write(Path(tmp), "game", "token")
            # The file is named after the product ID in Base64
            self.assertEqual(Path(tmp, ".DMMGamePlayer", "Z2FtZQ==").read_text(), "token")


if __name__ == "__main__":
    unittest.main()
