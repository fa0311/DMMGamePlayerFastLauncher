import tempfile
import tkinter
import unittest
from pathlib import Path
from unittest import mock

from lib.account import Account, AccountNotFoundError, DmmAccount, DmmLoginRequiredError, FileAccount
from lib.browser import Browser
from models.shortcut_data import BrowserConfigData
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
        with mock.patch("lib.account.browser_login", fake_browser_login), mock.patch.object(BrowserConfigData, "driver", return_value=None):
            return self.account.login()

    def test_not_found(self):
        with self.assertRaises(AccountNotFoundError):
            self.account.session()

    def test_login_stores_the_token(self):
        self.assertEqual(self.login().get_access_token(), "new")
        self.assertEqual(self.account.session().get_access_token(), "new")

    def test_login_without_browser_config_uses_the_default_browser(self):
        self.login()
        self.assertEqual(self.account.browser_config().browser.get(), Browser.EDGE.value)

    def test_login_keeps_the_browser_profile(self):
        self.login()
        profile = self.account.browser_config().profile_name.get()
        self.login()
        self.assertEqual(self.account.browser_config().profile_name.get(), profile)

    def test_failed_login_changes_nothing(self):
        with mock.patch("lib.account.browser_login", side_effect=RuntimeError), mock.patch.object(BrowserConfigData, "driver", return_value=None):
            with self.assertRaises(RuntimeError):
                self.account.login()
        self.assertFalse(self.account.token_path.exists())
        self.assertFalse(self.account.browser_config_path.exists())


class TestAccount(unittest.TestCase):
    def test_from_name(self):
        self.assertIsInstance(Account.from_name("ALWAYS_EXTRACT_FROM_DMM"), DmmAccount)
        self.assertEqual(Account.from_name("main"), FileAccount("main"))

    def test_dmm_account_cannot_login(self):
        with self.assertRaises(DmmLoginRequiredError):
            DmmAccount().login()


if __name__ == "__main__":
    unittest.main()
