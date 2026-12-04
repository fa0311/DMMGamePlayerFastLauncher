import unittest
from pathlib import Path

from lib.browser import Browser, BrowserNotSelectedError, BrowserLogin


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


class FakeSession:
    def __init__(self):
        self.code = None

    def get_login_url(self) -> str:
        return "https://accounts.dmm.com/login"

    def login(self, code: str):
        self.code = code


class TestBrowserLogin(unittest.TestCase):
    def test_waits_for_the_redirect(self):
        driver = FakeDriver(["https://accounts.dmm.com/login", "https://webdgp-gameplayer.games.dmm.com/login/success?code=abc"])
        session = FakeSession()
        BrowserLogin.login(session, driver)
        self.assertEqual(driver.opened, "https://accounts.dmm.com/login")
        self.assertEqual(session.code, "abc")
        self.assertTrue(driver.closed)

    def test_closes_the_browser_on_failure(self):
        class ClosedDriver(FakeDriver):
            @property
            def current_url(self) -> str:
                raise RuntimeError("window closed")

        driver = ClosedDriver([])
        with self.assertRaises(RuntimeError):
            BrowserLogin.login(FakeSession(), driver)
        self.assertTrue(driver.closed)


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
