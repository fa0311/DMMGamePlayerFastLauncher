import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cli import Launcher
from lib.browser import Browser
from lib.dgp_session import DgpSession
from lib.wine import Wine


class TestDevice(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.launcher = Launcher(Path(tmp.name).joinpath("data"), Browser.CHROME, [], Wine(["wine"]))
        self.device = {"mac_address": "00:00:00:00:00:00", "hdd_serial": "a", "motherboard": "b", "user_os": "win"}

    def test_keeps_the_device_of_the_first_run(self):
        with mock.patch.object(DgpSession, "DGP5_DEVICE_PARAMS", self.device):
            self.launcher.use_device()
        self.assertEqual(json.loads(self.launcher.device_path.read_text(encoding="utf-8")), self.device)

    def test_uses_the_kept_device(self):
        self.launcher.data_dir.mkdir()
        self.launcher.device_path.write_text(json.dumps(self.device), encoding="utf-8")
        with mock.patch.object(DgpSession, "DGP5_DEVICE_PARAMS", {}):
            self.launcher.use_device()
            self.assertEqual(DgpSession.DGP5_DEVICE_PARAMS, self.device)


if __name__ == "__main__":
    unittest.main()
