import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lib.game_install import GameInstall
from lib.process_manager import ProcessManager
from test_game_files import FakeResponse, FakeSession

CONTENTS = {"/game.exe": b"exe", "/data/a.bin": b"alpha" * 100}
SIGN = "CloudFront-Policy=a;CloudFront-Signature=b;CloudFront-Key-Pair-Id=c"


class InstallSession(FakeSession):
    """Serves a game of two files, along with the file lists by their URL."""

    API_DGP = "{0}"

    def __init__(self):
        super().__init__({f"https://cdn/product{path}": content for path, content in CONTENTS.items()})
        self.lists = {"/list": CONTENTS}

    def get_dgp(self, url: str):
        flags = {"timestamp": 1700000000000, "check_hash_flg": True, "force_delete_flg": False}
        files = [
            {"local_path": path, "path": f"product{path}", "size": len(content), "hash": hashlib.md5(content).hexdigest()} | flags for path, content in self.lists[url].items()
        ]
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
            "sign": SIGN,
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

    def test_modules_run_before_the_download(self):
        module = {"domain": "https://cdn", "dir_name": "vc", "exec_file_name": "vc.exe", "module_file_url": "/product/module/vc.exe", "sign": SIGN}
        account = FakeAccount(has_modules=True, modules=[module])
        account.session.contents["https://cdn/product/module/vc.exe"] = b"module"
        temp = self.base.joinpath("temp")

        def run(args: list[str]):
            self.assertEqual(Path(args[0]).read_bytes(), b"module")
            self.assertFalse(self.base.joinpath("Game").exists())

        with mock.patch.object(ProcessManager, "admin_run_wait", side_effect=run) as admin_run_wait, mock.patch("tempfile.gettempdir", return_value=str(temp)):
            GameInstall.fetch(account, "game", "GCL").download(self.base)
        admin_run_wait.assert_called_once_with([str(temp.joinpath("dmmgp", "vc", "vc.exe"))])
        self.assertTrue(self.base.joinpath("Game", "game.exe").exists())

    def test_installer_runs_in_the_folder_of_the_game(self):
        installer = {"installer_file_list_url": "/installer", "exec_file_name": "setup/setup.exe", "exec_file_param": None, "is_administrator": True, "sign": SIGN}
        account = FakeAccount(has_installer=True, installer=installer)
        account.session.lists["/installer"] = {"/setup/setup.exe": b"setup"}
        account.session.contents["https://cdn/product/setup/setup.exe"] = b"setup"
        directory = self.base.joinpath("Game")

        def run(args: list[str], cwd: str):
            self.assertEqual(Path(args[0]).read_bytes(), b"setup")

        with mock.patch.object(ProcessManager, "admin_run_wait", side_effect=run) as admin_run_wait:
            GameInstall.fetch(account, "game", "GCL").download(self.base)
        admin_run_wait.assert_called_once_with([str(directory.joinpath("setup/setup.exe")), ""], cwd=str(directory))
        self.assertTrue(directory.joinpath("game.exe").exists())

    def test_installer_without_elevation(self):
        installer = {"installer_file_list_url": "/installer", "exec_file_name": "setup.exe", "exec_file_param": "/S", "is_administrator": False, "sign": SIGN}
        account = FakeAccount(has_installer=True, installer=installer)
        account.session.lists["/installer"] = {"/setup.exe": b"setup"}
        account.session.contents["https://cdn/product/setup.exe"] = b"setup"
        directory = self.base.joinpath("Game")
        with mock.patch.object(ProcessManager, "run") as run:
            GameInstall.fetch(account, "game", "GCL").download(self.base)
        run.assert_called_once_with(f'"{directory.joinpath("setup.exe")}" /S', cwd=str(directory))
        run.return_value.wait.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
