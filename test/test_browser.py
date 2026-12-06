import unittest
from pathlib import Path
from unittest import mock

from dmmgameplayer.browser import Browser, BrowserLogin, BrowserNotSelectedError
from dmmgameplayer.login import LoginRedirect


class FakeDriver:
    def __init__(self, urls: list[str]):
        self.urls = urls
        self.opened = None
        self.closed = False

    def get(self, url: str):
        self.opened = url

    @property
    def current_url(self) -> str:
        return self.urls.pop(0) if len(self.urls) > 1 else self.urls[0]

    def quit(self):
        self.closed = True


class TestBrowserLogin(unittest.TestCase):
    def code(self, driver: FakeDriver) -> str:
        with mock.patch.object(Browser, "driver", return_value=driver) as started, mock.patch.object(BrowserLogin, "INTERVAL", 0):
            code = BrowserLogin(Browser.CHROME, ["--profile"]).code("https://accounts.dmm.com/login")
        started.assert_called_once_with(["--profile"])
        return code

    def test_waits_for_the_redirect(self):
        driver = FakeDriver(["https://accounts.dmm.com/login", "https://webdgp-gameplayer.games.dmm.com/login/success?code=abc"])
        self.assertEqual(self.code(driver), "abc")
        self.assertEqual(driver.opened, "https://accounts.dmm.com/login")
        self.assertTrue(driver.closed)

    def test_closes_the_browser_on_failure(self):
        class ClosedDriver(FakeDriver):
            @property
            def current_url(self) -> str:
                raise RuntimeError("window closed")

        driver = ClosedDriver([])
        with self.assertRaises(RuntimeError):
            self.code(driver)
        self.assertTrue(driver.closed)


class TestLoginRedirect(unittest.TestCase):
    def test_code_of_a_finished_login(self):
        self.assertEqual(LoginRedirect.code("https://webdgp-gameplayer.games.dmm.com/login/success?code=abc"), "abc")

    def test_another_page(self):
        self.assertIsNone(LoginRedirect.code("https://accounts.dmm.com/login/success?code=abc"))
        self.assertIsNone(LoginRedirect.code("https://webdgp-gameplayer.games.dmm.com/login?code=abc"))


class TestBrowser(unittest.TestCase):
    def test_from_config_value(self):
        self.assertIs(Browser("Edge"), Browser.EDGE)

    def test_not_selected(self):
        with self.assertRaises(BrowserNotSelectedError):
            Browser("")

    def test_profile_arguments(self):
        path = Path("profile")
        self.assertEqual(Browser.CHROME.profile_arguments(path), [f"--user-data-dir={path.absolute()}"])
        self.assertEqual(Browser.FIREFOX.profile_arguments(path), ["-profile", str(path.absolute())])


if __name__ == "__main__":
    unittest.main()
