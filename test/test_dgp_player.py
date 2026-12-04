import base64
import json
import tempfile
import unittest
from pathlib import Path

from Crypto.Random import get_random_bytes
from lib.dgp_player import DgpGameAlreadyInstalledError, DgpGameNotInstalledError, DgpPlayer
from win32 import win32crypt


class TestConfig(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.player = DgpPlayer(program_path=Path(tmp.name), data_path=Path(tmp.name))

    def test_no_config(self):
        self.assertEqual(self.player.config(), {"contents": []})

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

    def test_add_game_creates_the_config(self):
        player = DgpPlayer(program_path=self.player.program_path, data_path=self.player.data_path.joinpath("dmmgameplayer5"))
        self.assertFalse(player.is_installed("a"))
        player.add_game({"productId": "a", "gameType": "GCL"})
        self.assertEqual(player.config(), {"contents": [{"productId": "a", "gameType": "GCL"}]})
        self.assertTrue(player.is_installed("a"))

    def test_add_game_keeps_the_other_games(self):
        self.player.write_config({"contents": [{"productId": "a", "gameType": "GCL"}], "other": 1})
        self.player.add_game({"productId": "b", "gameType": "GCL"})
        self.assertEqual(self.player.config(), {"contents": [{"productId": "a", "gameType": "GCL"}, {"productId": "b", "gameType": "GCL"}], "other": 1})

    def test_add_game_already_installed(self):
        self.player.add_game({"productId": "a", "gameType": "GCL"})
        with self.assertRaises(DgpGameAlreadyInstalledError) as e:
            self.player.add_game({"productId": "a", "gameType": "GCL"})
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
