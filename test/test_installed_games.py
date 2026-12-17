import sys
import tempfile
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.joinpath("DMMGamePlayerFastLauncher")))

from dmmgameplayer.installed_games import DgpGameAlreadyInstalledError, DgpGameNotInstalledError, InstalledGames


def entry(product_id: str, installed: bool = True, version: str = "1") -> dict:
    """An entry of dmmgame.cnf as DMM GAMES PLAYER writes it. It keeps the one of an uninstalled game, pointing at the folder the games go to."""
    path = f"C:\\Games\\{product_id}" if installed else "C:\\Games"
    return {"productId": product_id, "gameType": "GCL", "detail": {"installed": installed, "version": version, "shortcut": "", "path": path, "keyBindSettingVer": ""}}


class TestInstalledGames(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.games = InstalledGames(Path(tmp.name).joinpath("dmmgameplayer5", "dmmgame.cnf"))

    def test_no_config(self):
        self.assertEqual(self.games.config(), {"contents": []})
        self.assertEqual(self.games.games(), [])
        self.assertFalse(self.games.is_installed("a"))

    def test_write_config(self):
        config = {"defaultInstallDir": "C:\\Games", "contents": [entry("a")]}
        self.games.write_config(config)
        self.assertEqual(self.games.config(), config)

    def test_game(self):
        self.games.write_config({"contents": [entry("b"), entry("a")]})
        self.assertEqual(self.games.game("a"), entry("a"))
        self.assertEqual([x["productId"] for x in self.games.games()], ["b", "a"])

    def test_game_not_installed(self):
        with self.assertRaises(DgpGameNotInstalledError) as e:
            self.games.game("a")
        self.assertEqual(e.exception.product_id, "a")

    def test_uninstalled_game_is_not_installed(self):
        self.games.write_config({"contents": [entry("a", installed=False), entry("b")]})
        self.assertFalse(self.games.is_installed("a"))
        self.assertEqual(self.games.games(), [entry("b")])
        with self.assertRaises(DgpGameNotInstalledError):
            self.games.game("a")
        with self.assertRaises(DgpGameNotInstalledError):
            self.games.set_version("a", "2")

    def test_set_version_keeps_the_rest(self):
        self.games.write_config({"defaultInstallDir": "C:\\Games", "contents": [entry("a"), entry("b")]})
        self.games.set_version("a", "2")
        self.assertEqual(self.games.config(), {"defaultInstallDir": "C:\\Games", "contents": [entry("a", version="2"), entry("b")]})

    def test_add_game_creates_the_config(self):
        game = entry("a")
        game["detail"]["path"] = str(Path("games", "a"))
        self.games.add_game(game)
        self.assertEqual(self.games.config(), {"contents": [game], "defaultInstallDir": "games"})
        self.assertTrue(self.games.is_installed("a"))

    def test_add_game_keeps_the_other_games(self):
        game = entry("b")
        game["detail"]["path"] = str(Path("other", "b"))
        self.games.write_config({"defaultInstallDir": "C:\\Games", "contents": [entry("a")]})
        self.games.add_game(game)
        self.assertEqual(self.games.config(), {"defaultInstallDir": "other", "contents": [entry("a"), game]})

    def test_remove_game(self):
        self.games.write_config({"defaultInstallDir": "C:\\Games", "contents": [entry("a"), entry("b")]})
        self.games.remove_game("a")
        self.assertEqual(self.games.config(), {"defaultInstallDir": "C:\\Games", "contents": [entry("b")]})

    def test_remove_game_not_installed(self):
        self.games.write_config({"contents": [entry("a", installed=False)]})
        with self.assertRaises(DgpGameNotInstalledError):
            self.games.remove_game("a")

    def test_add_game_replaces_the_entry_of_an_uninstalled_game(self):
        self.games.write_config({"defaultInstallDir": "C:\\Games", "contents": [entry("a", installed=False), entry("b")]})
        game = entry("a", version="2")
        game["detail"]["path"] = str(Path("games", "a"))
        self.games.add_game(game)
        self.assertEqual(self.games.config(), {"defaultInstallDir": "games", "contents": [entry("b"), game]})

    def test_add_game_already_installed(self):
        self.games.add_game(entry("a"))
        with self.assertRaises(DgpGameAlreadyInstalledError):
            self.games.add_game(entry("a"))


if __name__ == "__main__":
    unittest.main()
