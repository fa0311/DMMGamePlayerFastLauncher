import hashlib
import tempfile
import unittest
from pathlib import Path

from lib.game_install import GameInstall, GameInstallerRequiredError
from test_game_files import FakeResponse, FakeSession

CONTENTS = {"/game.exe": b"exe", "/data/a.bin": b"alpha" * 100}


class InstallSession(FakeSession):
    """Serves a game of two files, along with their file list."""

    API_DGP = "{0}"

    def __init__(self):
        super().__init__({f"https://cdn/product{path}": content for path, content in CONTENTS.items()})

    def get_dgp(self, url: str):
        flags = {"timestamp": 1700000000000, "check_hash_flg": True, "force_delete_flg": False}
        files = [{"local_path": path, "path": f"product{path}", "size": len(content), "hash": hashlib.md5(content).hexdigest()} | flags for path, content in CONTENTS.items()]
        response = FakeResponse(b"")
        response.json = lambda: {"data": {"domain": "https://cdn", "file_list": files}}
        return response


class FakeAccount:
    def __init__(self, **install):
        self.session = InstallSession()
        self.install = {
            "has_installer": False,
            "has_modules": False,
            "install_dir": "Game",
            "file_list_url": "/list",
            "latest_version": "1.2.3",
            "sign": "CloudFront-Policy=a;CloudFront-Signature=b;CloudFront-Key-Pair-Id=c",
        } | install

    def install_game(self, product_id: str, game_type: str):
        return self.session, {"result_code": 100, "data": self.install}


class TestGameInstall(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def test_download(self):
        GameInstall.fetch(FakeAccount(), "game", "GCL").download(self.base)
        for path, content in CONTENTS.items():
            self.assertEqual(self.base.joinpath("Game", path[1:]).read_bytes(), content)

    def test_content(self):
        content = GameInstall.fetch(FakeAccount(), "game", "GCL").content(self.base)
        detail = {"installed": True, "path": str(self.base.joinpath("Game")), "version": "1.2.3", "shortcut": "", "keyBindSettingVer": ""}
        self.assertEqual(content, {"productId": "game", "gameType": "GCL", "detail": detail})

    def test_installer_required(self):
        for flag in ("has_installer", "has_modules"):
            with self.assertRaises(GameInstallerRequiredError) as e:
                GameInstall.fetch(FakeAccount(**{flag: True}), "game", "GCL")
            self.assertEqual(e.exception.product_id, "game")


if __name__ == "__main__":
    unittest.main()
