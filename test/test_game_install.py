import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dmmgameplayer.game_install import GameInstall, GameUninstall, PrefixProgramRunner, ProgramRunner
from test_game_files import FakeResponse, FakeSession

CONTENTS = {"/game.exe": b"exe", "/data/a.bin": b"alpha" * 100}
SIGN = "CloudFront-Policy=a;CloudFront-Signature=b;CloudFront-Key-Pair-Id=c"


class InstallSession(FakeSession):
    """Serves a game of two files, along with the file lists by their URL."""

    API_DGP = "{0}"

    def __init__(self):
        super().__init__({f"https://cdn/product{path}": content for path, content in CONTENTS.items()})
        self.lists = {"/list": CONTENTS}
        self.install_data: dict = {}
        self.uninstall_data: dict = {}

    def install(self, product_id: str, game_type: str):
        response = FakeResponse(b"")
        response.json = lambda: {"result_code": 100, "data": self.install_data}
        return response

    def uninstall(self, product_id: str, game_type: str):
        response = FakeResponse(b"")
        response.json = lambda: {"result_code": 100, "data": self.uninstall_data}
        return response

    def get_dgp(self, url: str):
        flags = {"timestamp": 1700000000000, "check_hash_flg": True, "force_delete_flg": False}
        files = [
            {"local_path": path, "path": f"product{path}", "size": len(content), "hash": hashlib.md5(content).hexdigest()} | flags for path, content in self.lists[url].items()
        ]
        response = FakeResponse(b"")
        response.json = lambda: {"data": {"domain": "https://cdn", "file_list": files}}
        return response


class FakeRunner(ProgramRunner):
    """Remembers the programs it was asked to run, with their content and whether the game was there by then."""

    def __init__(self, game: Path):
        self.game = game
        self.runs: list[tuple[Path, bytes, str, Path, bool, bool]] = []

    def run(self, path: Path, param: str, directory: Path, admin: bool) -> None:
        self.runs.append((path, path.read_bytes(), param, directory, admin, self.game.exists()))


def install_session(**install) -> InstallSession:
    session = InstallSession()
    session.install_data = {"has_installer": False, "has_modules": False, "install_dir": "Game", "file_list_url": "/list", "latest_version": "1.2.3", "sign": SIGN} | install
    return session


class TestGameInstall(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def test_download(self):
        GameInstall.fetch(install_session(), "game", "GCL").download(self.base, FakeRunner(self.base))
        for path, content in CONTENTS.items():
            self.assertEqual(self.base.joinpath("Game", path[1:]).read_bytes(), content)

    def test_base_that_is_the_folder_of_the_game(self):
        game = self.base.joinpath("Game")
        install = GameInstall.fetch(install_session(), "game", "GCL")
        self.assertEqual(install.directory(game), game.joinpath("Game"))
        game.mkdir()
        self.assertEqual(install.directory(game), game)

    def test_content(self):
        content = GameInstall.fetch(install_session(), "game", "GCL").content(self.base)
        detail = {"installed": True, "path": str(self.base.joinpath("Game")), "version": "1.2.3", "shortcut": "", "keyBindSettingVer": ""}
        self.assertEqual(content, {"productId": "game", "gameType": "GCL", "detail": detail})

    def test_modules_run_before_the_download(self):
        module = {"domain": "https://cdn", "dir_name": "vc", "exec_file_name": "vc.exe", "module_file_url": "/product/module/vc.exe", "sign": SIGN}
        session = install_session(has_modules=True, modules=[module])
        session.contents["https://cdn/product/module/vc.exe"] = b"module"
        temp = self.base.joinpath("temp")
        runner = FakeRunner(self.base.joinpath("Game", "game.exe"))
        with mock.patch("tempfile.gettempdir", return_value=str(temp)):
            GameInstall.fetch(session, "game", "GCL").download(self.base, runner)
        path = temp.joinpath("dmmgp", "vc", "vc.exe")
        self.assertEqual(runner.runs, [(path, b"module", "", path.parent, True, False)])
        self.assertTrue(self.base.joinpath("Game", "game.exe").exists())

    def test_installer_runs_in_the_folder_of_the_game(self):
        installer = {"installer_file_list_url": "/installer", "exec_file_name": "setup/setup.exe", "exec_file_param": None, "is_administrator": True, "sign": SIGN}
        session = install_session(has_installer=True, installer=installer)
        session.lists["/installer"] = {"/setup/setup.exe": b"setup"}
        session.contents["https://cdn/product/setup/setup.exe"] = b"setup"
        directory = self.base.joinpath("Game")
        runner = FakeRunner(directory.joinpath("game.exe"))
        GameInstall.fetch(session, "game", "GCL").download(self.base, runner)
        self.assertEqual(runner.runs, [(directory.joinpath("setup/setup.exe"), b"setup", "", directory, True, False)])
        self.assertTrue(directory.joinpath("game.exe").exists())

    def test_installer_without_elevation(self):
        installer = {"installer_file_list_url": "/installer", "exec_file_name": "setup.exe", "exec_file_param": "/S", "is_administrator": False, "sign": SIGN}
        session = install_session(has_installer=True, installer=installer)
        session.lists["/installer"] = {"/setup.exe": b"setup"}
        session.contents["https://cdn/product/setup.exe"] = b"setup"
        directory = self.base.joinpath("Game")
        runner = FakeRunner(directory.joinpath("game.exe"))
        GameInstall.fetch(session, "game", "GCL").download(self.base, runner)
        self.assertEqual(runner.runs, [(directory.joinpath("setup.exe"), b"setup", "/S", directory, False, False)])


class TestGameUninstall(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.game = Path(temp.name).joinpath("Game")
        self.game.joinpath("data").mkdir(parents=True)
        self.game.joinpath("data", "a.bin").write_bytes(b"alpha")
        self.game.joinpath("uninstall.exe").write_bytes(b"uninstaller")

    def uninstall(self, **data) -> GameUninstall:
        session = InstallSession()
        session.uninstall_data = {"install_dir": "Game", "is_exec_uninstall_file": False, "uninstall_file_name": "", "uninstall_file_param": ""} | data
        return GameUninstall.fetch(session, "game", "GCL")

    def test_deletes_the_folder(self):
        runner = FakeRunner(self.game)
        self.uninstall().run(self.game, runner)
        self.assertFalse(self.game.exists())
        self.assertEqual(runner.runs, [])

    def test_folder_already_deleted(self):
        self.uninstall().run(self.game.joinpath("missing"), FakeRunner(self.game))
        self.assertTrue(self.game.exists())

    def test_runs_the_uninstaller_of_the_game(self):
        runner = FakeRunner(self.game)
        self.uninstall(is_exec_uninstall_file=True, uninstall_file_name="uninstall.exe", uninstall_file_param="/S").run(self.game, runner)
        self.assertEqual(runner.runs, [(self.game.joinpath("uninstall.exe"), b"uninstaller", "/S", self.game, True, True)])
        self.assertTrue(self.game.joinpath("data", "a.bin").exists())


class TestPrefixProgramRunner(unittest.TestCase):
    def test_run(self):
        with mock.patch("dmmgameplayer.game_install.subprocess.run") as run:
            PrefixProgramRunner(["gamemoderun", "wine"]).run(Path("setup.exe"), "/S /v", Path("game"), admin=True)
        run.assert_called_once_with(["gamemoderun", "wine", "setup.exe", "/S", "/v"], cwd=Path("game"))

    def test_a_program_that_ends_with_an_error(self):
        # 1638: another version of the product is installed already
        PrefixProgramRunner([sys.executable, "-c", "import sys; sys.exit(1638 % 256)"]).run(Path("vc_redist.exe"), "", Path.cwd(), admin=True)


if __name__ == "__main__":
    unittest.main()
