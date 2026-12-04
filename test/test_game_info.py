import unittest
from pathlib import Path
from unittest import mock

from models.game_info import GameInfo


class TestGameInfo(unittest.TestCase):
    def test_from_response(self):
        game = {"productId": "a", "detail": {"path": "C:/games/a"}}
        response = {"data": {"title": "Title", "exec_file_name": "a.exe", "is_administrator": True}}
        self.assertEqual(GameInfo.from_response(game, response), GameInfo(title="Title", exec_path=Path("C:/games/a").joinpath("a.exe"), is_administrator=True))

    def test_shortcut_name_drops_reserved_characters(self):
        self.assertEqual(GameInfo(title="a:b/c", exec_path=Path("a.exe"), is_administrator=False).shortcut_name("file"), "abc")

    def test_shortcut_name_falls_back_to_the_filename(self):
        game = GameInfo(title="ゲーム", exec_path=Path("a.exe"), is_administrator=False)
        with mock.patch("models.game_info.get_default_locale", return_value=("en_US", "cp1252")):
            self.assertEqual(game.shortcut_name("file"), "file")
        with mock.patch("models.game_info.get_default_locale", return_value=("ja_JP", "cp932")):
            self.assertEqual(game.shortcut_name("file"), "ゲーム")


if __name__ == "__main__":
    unittest.main()
