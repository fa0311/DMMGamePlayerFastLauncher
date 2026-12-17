import json
import sys
import tempfile
import unittest
from base64 import b64encode
from pathlib import Path
from unittest import mock

from dmmgameplayer.client import DMMClient, FileTokenStore, LaunchInfo
from dmmgameplayer.dgp_session import Device, DgpLoginRequiredError, DgpSession
from dmmgameplayer.game_files import UpdatePhase, UpdateProgress
from dmmgameplayer.installed_games import DgpGameAlreadyInstalledError, InstalledGame
from dmmgameplayer.login import Login
from test_game_files import FakeResponse
from test_game_install import CONTENTS, FakeRunner, InstallSession, install_session


class FakeLogin(Login):
    def __init__(self):
        self.urls: list[str] = []

    def code(self, url: str) -> str:
        self.urls.append(url)
        return "code"


class LaunchSession(InstallSession):
    def launch(self, product_id: str, game_type: str):
        response = FakeResponse(b"")
        response.json = lambda: {"result_code": 100, "data": {"exec_file_name": "game.exe", "execute_args": '/id=1 "/name=a b"', "drm_auth_token": "drm"}}
        return response


class ClientCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.data = self.base.joinpath("data")
        self.games = self.base.joinpath("games")
        self.login = FakeLogin()
        self.client = DMMClient.at(self.data, self.login, FakeRunner(self.games))

    def use(self, session) -> None:
        """Answer the requests of the client with session, as the one of a logged in user."""
        patch = mock.patch.object(DMMClient, "session", return_value=session)
        patch.start()
        self.addCleanup(patch.stop)


class TestFileTokenStore(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = FileTokenStore(Path(temp.name).joinpath("data", "token.json"))

    def test_nothing_written(self):
        self.assertIsNone(self.store.read())

    def test_reads_what_was_written(self):
        self.store.write({"accessToken": "a"})
        self.store.write({"accessToken": "b"})
        self.assertEqual(self.store.read(), {"accessToken": "b"})

    @unittest.skipIf(sys.platform == "win32", "Windows has no such permissions")
    def test_only_the_user_may_read_it(self):
        self.store.write({"accessToken": "a"})
        self.assertEqual(self.store.path.stat().st_mode & 0o777, 0o600)


class TestDevice(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name).joinpath("data", "device.json")

    def test_keeps_the_device_of_the_first_run(self):
        device = Device.of_file(self.path)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), device.params)
        self.assertEqual(Device.of_file(self.path), device)

    def test_a_new_device_differs(self):
        self.assertNotEqual(Device.random(), Device.random())

    def test_the_session_tells_its_device(self):
        session = DgpSession(device={"mac_address": "00"})
        with mock.patch.object(DgpSession, "post_dgp") as post:
            session.post_device_dgp("url", json={"a": "b"})
        post.assert_called_once_with("url", json={"a": "b", "mac_address": "00"})


class TestLogin(ClientCase):
    def answer(self, session: DgpSession, url: str, json=None, **kwargs):
        """The API of DMM for a user whose access token "kept" is still accepted."""
        response = mock.Mock()
        if url == DgpSession.LOGIN_URL:
            response.json.return_value = {"result_code": 100, "data": {"url": "https://accounts.dmm.com/login"}}
        elif url == DgpSession.ACCESS_TOKEN:
            response.json.return_value = {"result_code": 100, "data": {"access_token": f"token of {json['code']}"}}
        elif session.get_access_token() in ("kept", "token of code"):
            response.json.return_value = {"result_code": 100, "data": {}}
        else:
            response.json.return_value = {"result_code": DgpLoginRequiredError.RESULT_CODE, "data": None, "error": None}
        return response

    def session(self, **kwargs) -> DgpSession:
        with mock.patch.object(DgpSession, "post_dgp", autospec=True, side_effect=self.answer):
            return self.client.session(**kwargs)

    def test_first_run_logs_in_and_keeps_the_token(self):
        session = self.session()
        self.assertEqual(self.login.urls, ["https://accounts.dmm.com/login"])
        self.assertEqual(session.actauth, {"accessToken": "token of code"})
        self.assertEqual(self.client.token_store.read(), {"accessToken": "token of code"})
        self.assertEqual(session.device, self.client.device.params)

    def test_kept_token_needs_no_login(self):
        self.client.token_store.write({"accessToken": "kept"})
        self.assertEqual(self.session().actauth, {"accessToken": "kept"})
        self.assertEqual(self.login.urls, [])

    def test_rejected_token_logs_in_again(self):
        self.client.token_store.write({"accessToken": "old"})
        self.assertEqual(self.session().actauth, {"accessToken": "token of code"})
        self.assertEqual(self.client.token_store.read(), {"accessToken": "token of code"})

    def test_adult(self):
        self.client.token_store.write({"accessToken": "kept"})
        self.assertEqual(self.session().session.cookies.get("age_check_done"), "0")
        self.assertEqual(self.session(adult=True).session.cookies.get("age_check_done"), "1")


class TestGames(ClientCase):
    def test_install(self):
        self.use(install_session())
        game = self.client.install("game", "GCL", self.games)
        self.assertEqual(game, InstalledGame("game", "GCL", self.games.joinpath("Game"), "1.2.3"))
        self.assertEqual(self.client.installed_games(), [game])
        for path, content in CONTENTS.items():
            self.assertEqual(game.path.joinpath(path[1:]).read_bytes(), content)

    def test_install_twice(self):
        self.use(install_session())
        self.client.install("game", "GCL", self.games)
        with self.assertRaises(DgpGameAlreadyInstalledError):
            self.client.install("game", "GCL", self.games)

    def test_update_to_a_new_version(self):
        self.use(install_session())
        game = self.client.install("game", "GCL", self.games)
        game.path.joinpath("game.exe").write_bytes(b"old")
        self.client.update("game")
        self.assertEqual(game.path.joinpath("game.exe").read_bytes(), b"old")
        self.use(install_session(latest_version="1.2.4"))
        self.client.update("game")
        self.assertEqual(game.path.joinpath("game.exe").read_bytes(), CONTENTS["/game.exe"])
        self.assertEqual(self.client.installed_game("game").version, "1.2.4")

    def test_uninstall(self):
        session = install_session()
        session.uninstall_data = {"is_exec_uninstall_file": False}
        self.use(session)
        game = self.client.install("game", "GCL", self.games)
        self.client.uninstall("game")
        self.assertFalse(game.path.exists())
        self.assertEqual(self.client.installed_games(), [])

    def test_launch_info(self):
        session = LaunchSession()
        session.install_data = install_session().install_data
        self.use(session)
        game = self.client.install("game", "GCL", self.games)
        info = self.client.launch_info("game")
        self.assertEqual(info, LaunchInfo("game", game.path.joinpath("game.exe"), ["/id=1", "/name=a b"], "drm"))
        self.assertEqual(info.directory, game.path)
        self.assertEqual(info.command(["wine"]), ["wine", str(game.path.joinpath("game.exe")), "/id=1", "/name=a b"])


class TestLaunchInfo(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.profile = Path(temp.name)

    def test_drm_auth_token(self):
        LaunchInfo("game", Path("game.exe"), [], "drm").write_drm_auth_token(self.profile)
        name = b64encode(b"game").decode()
        self.assertEqual(self.profile.joinpath(".DMMGamePlayer", name).read_text(), "drm")

    def test_game_without_drm(self):
        LaunchInfo("game", Path("game.exe"), [], None).write_drm_auth_token(self.profile)
        self.assertEqual(list(self.profile.iterdir()), [])

    def test_tokens_are_not_printed(self):
        self.assertNotIn("secret", repr(LaunchInfo("game", Path("game.exe"), ["/token=secret"], "secret")))


class TestProgressListener(unittest.TestCase):
    def test_hears_every_change(self):
        heard = []
        progress = UpdateProgress(lambda *state: heard.append(state))
        progress.start(UpdatePhase.DOWNLOAD, 10)
        progress.add(4)
        progress.add(6)
        self.assertEqual(heard, [(UpdatePhase.DOWNLOAD, 0, 10), (UpdatePhase.DOWNLOAD, 4, 10), (UpdatePhase.DOWNLOAD, 10, 10)])


if __name__ == "__main__":
    unittest.main()
