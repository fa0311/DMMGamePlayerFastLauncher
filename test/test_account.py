import tempfile
import tkinter
import unittest
from pathlib import Path
from unittest import mock

from lib.account import Account, AccountNotFoundError, DmmAccount, DmmLoginRequiredError, FileAccount
from lib.browser import Browser, BrowserLogin
from lib.dgp_session import DgpLoginRequiredError
from models.browser_config_data import BrowserConfigData
from static.config import DataPathConfig


def fake_browser_login(session, driver):
    session.actauth = {"accessToken": "new"}


class TestFileAccount(unittest.TestCase):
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
        self.account = FileAccount("main")

    def login(self):
        browser_config = self.account.browser_config() or BrowserConfigData(browser=tkinter.StringVar(value=Browser.EDGE.value))
        with mock.patch.object(BrowserLogin, "login", fake_browser_login), mock.patch.object(BrowserConfigData, "driver", return_value=None):
            return self.account.login(browser_config)

    def test_not_found(self):
        with self.assertRaises(AccountNotFoundError):
            self.account.session()

    def test_no_browser_config(self):
        self.assertIsNone(self.account.browser_config())

    def test_login_stores_the_token(self):
        self.assertEqual(self.login().get_access_token(), "new")
        self.assertEqual(self.account.session().get_access_token(), "new")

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


class TestAccount(unittest.TestCase):
    def test_from_name(self):
        self.assertIsInstance(Account.from_name("ALWAYS_EXTRACT_FROM_DMM"), DmmAccount)
        self.assertEqual(Account.from_name("main"), FileAccount("main"))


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

    def install(self, product_id: str, game_type: str) -> FakeResponse:
        return FakeResponse(self.result_code)


class TestLaunchGame(unittest.TestCase):
    expired, valid = FakeSession(203), FakeSession(100)

    def test_valid_token(self):
        with mock.patch.object(FileAccount, "session", return_value=self.valid):
            session, response = FileAccount("main").launch_game("game", "GCL")
        self.assertIs(session, self.valid)
        self.assertEqual(response["result_code"], 100)

    def test_expired_token_logs_in_again(self):
        browser_config = object()
        with (
            mock.patch.object(FileAccount, "session", return_value=self.expired),
            mock.patch.object(FileAccount, "browser_config", return_value=browser_config),
            mock.patch.object(FileAccount, "login", return_value=self.valid) as login,
        ):
            session, _ = FileAccount("main").launch_game("game", "GCL")
        login.assert_called_once_with(browser_config)
        self.assertIs(session, self.valid)

    def test_expired_token_without_browser_config(self):
        with mock.patch.object(FileAccount, "session", return_value=self.expired), mock.patch.object(FileAccount, "browser_config", return_value=None):
            with self.assertRaises(DgpLoginRequiredError):
                FileAccount("main").launch_game("game", "GCL")

    def test_install_logs_in_again(self):
        with (
            mock.patch.object(FileAccount, "session", return_value=self.expired),
            mock.patch.object(FileAccount, "browser_config", return_value=object()),
            mock.patch.object(FileAccount, "login", return_value=self.valid),
        ):
            session, _ = FileAccount("main").install_game("game", "GCL")
        self.assertIs(session, self.valid)

    def test_expired_token_of_dmm(self):
        with mock.patch.object(DmmAccount, "session", return_value=self.expired):
            with self.assertRaises(DmmLoginRequiredError):
                DmmAccount().launch_game("game", "GCL")


if __name__ == "__main__":
    unittest.main()
