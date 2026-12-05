import base64
import json
import tempfile
import unittest
from pathlib import Path

from Crypto.Random import get_random_bytes
from lib.dgp_player import DgpPlayer
from lib.operating_system import OperatingSystem


class TestToken(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.player = DgpPlayer(program_path=Path(tmp.name), data_path=Path(tmp.name))

    def test_logged_out(self):
        self.assertEqual(self.player.token(), {})

    def test_write_token(self):
        key = b"DPAPI" + OperatingSystem.current().protect(get_random_bytes(32))
        local_state = {"os_crypt": {"encrypted_key": base64.b64encode(key).decode()}}
        self.player.data_path.joinpath("Local State").write_text(json.dumps(local_state), encoding="utf-8")

        self.player.write_token({"accessToken": "token"})
        self.assertTrue(self.player.token_path.read_bytes().startswith(b"v10"))
        self.assertEqual(self.player.token(), {"accessToken": "token"})


if __name__ == "__main__":
    unittest.main()
