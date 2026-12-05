import sys
import tempfile
import tkinter
import unittest
from pathlib import Path
from unittest import mock

from lib.account import Account, AccountNotFoundError
from lib.browser import Browser, BrowserLogin
from lib.dgp_session import DgpLoginRequiredError
from models.browser_config_data import BrowserConfigData
from static.config import DataPathConfig


def fake_browser_login(session, driver):
    session.actauth = {"accessToken": "new"}


class TestAccount(unittest.TestCase):
    def setUp(self):
        self.root = tkinter.Tk()
        self.addCleanup(self.root.destroy)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name in ("ACCOUNT", "BROWSER_CONFIG", "BROWSER_PROFILE"):
            path = Path(tmp.name).joinpath(name)
            path.mkdir()
            patch = mock.patch.object(DataPathConfig, name, path)
            patch.start()
            self.addCleanup(patch.stop)
        self.account = Account("main")

    def login(self):
        browser_config = self.account.browser_config() or BrowserConfigData(browser=tkinter.StringVar(value=Browser.EDGE.value))
        with mock.patch.object(BrowserLogin, "login", fake_browser_login), mock.patch.object(BrowserConfigData, "driver", return_value=None):
            return self.account.login(browser_config)

    def test_names(self):
        self.assertEqual(Account.names(), [])
        self.login()
        DataPathConfig.ACCOUNT.joinpath("note.txt").write_text("")
        self.assertEqual(Account.names(), ["main"])

    def test_not_found(self):
        with self.assertRaises(AccountNotFoundError):
            self.account.session()

    def test_no_browser_config(self):
        self.assertIsNone(self.account.browser_config())

    def test_login_stores_the_token(self):
        self.assertEqual(self.login().get_access_token(), "new")
        self.assertEqual(self.account.session().get_access_token(), "new")

    @unittest.skipIf(sys.platform == "win32", "Windows protects the token with DPAPI instead")
    def test_token_is_only_readable_by_the_user(self):
        self.login()
        self.assertEqual(self.account.token_path.stat().st_mode & 0o777, 0o600)

    def test_login_keeps_the_browser_profile(self):
        self.login()
        profile = self.account.browser_config().profile_name.get()
        self.login()
        self.assertEqual(self.account.browser_config().profile_name.get(), profile)

    def test_failed_login_changes_nothing(self):
        browser_config = BrowserConfigData(browser=tkinter.StringVar(value=Browser.EDGE.value))
        with mock.patch.object(BrowserLogin, "login", side_effect=RuntimeError), mock.patch.object(BrowserConfigData, "driver", return_value=None):
            with self.assertRaises(RuntimeError):
                self.account.login(browser_config)
        self.assertFalse(self.account.token_path.exists())
        self.assertFalse(self.account.browser_config_path.exists())


class FakeResponse:
    def __init__(self, result_code: int):
        self.result_code = result_code

    def json(self) -> dict:
        return {"result_code": self.result_code, "data": {}, "error": None}


class FakeSession:
    def __init__(self, result_code: int):
        self.result_code = result_code

    def lunch(self, product_id: str, game_type: str) -> FakeResponse:
        return FakeResponse(self.result_code)

    USER_INFO = "userinfo"

    def post_dgp(self, url: str) -> FakeResponse:
        return FakeResponse(self.result_code)


class TestLaunchGame(unittest.TestCase):
    expired, valid = FakeSession(203), FakeSession(100)

    def test_valid_token(self):
        with mock.patch.object(Account, "session", return_value=self.valid):
            session, response = Account("main").launch_game("game", "GCL")
        self.assertIs(session, self.valid)
        self.assertEqual(response["result_code"], 100)

    def test_expired_token_logs_in_again(self):
        browser_config = object()
        with (
            mock.patch.object(Account, "session", return_value=self.expired),
            mock.patch.object(Account, "browser_config", return_value=browser_config),
            mock.patch.object(Account, "login", return_value=self.valid) as login,
        ):
            session, _ = Account("main").launch_game("game", "GCL")
        login.assert_called_once_with(browser_config)
        self.assertIs(session, self.valid)

    def test_expired_token_without_browser_config(self):
        with mock.patch.object(Account, "session", return_value=self.expired), mock.patch.object(Account, "browser_config", return_value=None):
            with self.assertRaises(DgpLoginRequiredError):
                Account("main").launch_game("game", "GCL")

    def test_valid_session_logs_in_again(self):
        with (
            mock.patch.object(Account, "session", return_value=self.expired),
            mock.patch.object(Account, "browser_config", return_value=object()),
            mock.patch.object(Account, "login", return_value=self.valid),
        ):
            session = Account("main").valid_session()
        self.assertIs(session, self.valid)


if __name__ == "__main__":
    unittest.main()
