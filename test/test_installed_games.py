import sys
import tempfile
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.joinpath("DMMGamePlayerFastLauncher")))

from lib.installed_games import DgpGameAlreadyInstalledError, DgpGameNotInstalledError, InstalledGames


class TestInstalledGames(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.games = InstalledGames(Path(tmp.name).joinpath("dmmgameplayer5", "dmmgame.cnf"))

    def test_no_config(self):
        self.assertEqual(self.games.config(), {"contents": []})
        self.assertFalse(self.games.is_installed("a"))

    def test_write_config(self):
        config = {"contents": [{"productId": "a", "gameType": "GCL"}]}
        self.games.write_config(config)
        self.assertEqual(self.games.config(), config)

    def test_find_game(self):
        game = {"productId": "a", "gameType": "GCL"}
        config = {"contents": [{"productId": "b", "gameType": "GCL"}, game]}
        self.assertIs(InstalledGames.find_game(config, "a"), game)

    def test_game_not_installed(self):
        with self.assertRaises(DgpGameNotInstalledError) as e:
            InstalledGames.find_game({"contents": []}, "a")
        self.assertEqual(e.exception.product_id, "a")

    def test_add_game_creates_the_config(self):
        self.games.add_game({"productId": "a", "gameType": "GCL"})
        self.assertEqual(self.games.config(), {"contents": [{"productId": "a", "gameType": "GCL"}]})
        self.assertTrue(self.games.is_installed("a"))

    def test_add_game_keeps_the_other_games(self):
        self.games.write_config({"contents": [{"productId": "a", "gameType": "GCL"}], "other": 1})
        self.games.add_game({"productId": "b", "gameType": "GCL"})
        self.assertEqual(self.games.config(), {"contents": [{"productId": "a", "gameType": "GCL"}, {"productId": "b", "gameType": "GCL"}], "other": 1})

    def test_add_game_already_installed(self):
        self.games.add_game({"productId": "a", "gameType": "GCL"})
        with self.assertRaises(DgpGameAlreadyInstalledError) as e:
            self.games.add_game({"productId": "a", "gameType": "GCL"})
        self.assertEqual(e.exception.product_id, "a")


if __name__ == "__main__":
    unittest.main()
