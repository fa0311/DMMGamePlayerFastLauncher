import base64
import json
import tempfile
import unittest
from pathlib import Path

from Crypto.Random import get_random_bytes
from lib.dgp_player import DgpConfigNotFoundError, DgpGameNotInstalledError, DgpPlayer
from win32 import win32crypt


class TestConfig(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.player = DgpPlayer(program_path=Path(tmp.name), data_path=Path(tmp.name))

    def test_config_not_found(self):
        with self.assertRaises(DgpConfigNotFoundError) as e:
            self.player.config()
        self.assertEqual(e.exception.path, self.player.config_path)

    def test_write_config(self):
        config = {"contents": [{"productId": "a", "gameType": "GCL"}]}
        self.player.write_config(config)
        self.assertEqual(self.player.config(), config)

    def test_find_game(self):
        game = {"productId": "a", "gameType": "GCL"}
        config = {"contents": [{"productId": "b", "gameType": "GCL"}, game]}
        self.assertIs(DgpPlayer.find_game(config, "a"), game)

    def test_game_not_installed(self):
        with self.assertRaises(DgpGameNotInstalledError) as e:
            DgpPlayer.find_game({"contents": []}, "a")
        self.assertEqual(e.exception.product_id, "a")


class TestToken(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.player = DgpPlayer(program_path=Path(tmp.name), data_path=Path(tmp.name))

    def test_logged_out(self):
        self.assertEqual(self.player.token(), {})

    def test_write_token(self):
        key = b"DPAPI" + win32crypt.CryptProtectData(get_random_bytes(32))
        local_state = {"os_crypt": {"encrypted_key": base64.b64encode(key).decode()}}
        self.player.data_path.joinpath("Local State").write_text(json.dumps(local_state), encoding="utf-8")

        self.player.write_token({"accessToken": "token"})
        self.assertTrue(self.player.token_path.read_bytes().startswith(b"v10"))
        self.assertEqual(self.player.token(), {"accessToken": "token"})


if __name__ == "__main__":
    unittest.main()
