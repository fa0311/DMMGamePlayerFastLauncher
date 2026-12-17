import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dmmgameplayer.wine import DrmAuthToken, WinePrefix


class TestWinePrefix(unittest.TestCase):
    def test_default(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("WINEPREFIX", None)
            self.assertEqual(WinePrefix.current().path, Path.home().joinpath(".wine"))

    def test_environment_variable(self):
        with mock.patch.dict(os.environ, {"WINEPREFIX": "prefix"}):
            self.assertEqual(WinePrefix.current().program_files(), Path("prefix", "drive_c", "Program Files"))


class TestDrmAuthToken(unittest.TestCase):
    def test_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            DrmAuthToken.write(Path(tmp), "game", "token")
            # The file is named after the product ID in Base64
            self.assertEqual(Path(tmp, ".DMMGamePlayer", "Z2FtZQ==").read_text(), "token")


if __name__ == "__main__":
    unittest.main()
