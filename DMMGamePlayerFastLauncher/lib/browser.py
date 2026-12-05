import time
import urllib.parse
from collections.abc import Iterable
from enum import StrEnum
from pathlib import Path

from lib.dgp_session import DgpSession
from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.firefox.options import Options as FirefoxOptions

Driver = webdriver.Chrome | webdriver.Edge | webdriver.Firefox


class BrowserNotSelectedError(ValueError):
    def __init__(self, name: object):
        self.name = name
        super().__init__(f"{name!r} is not a supported browser")


class Browser(StrEnum):
    CHROME = "Chrome"
    EDGE = "Edge"
    FIREFOX = "Firefox"

    @classmethod
    def _missing_(cls, value: object):
        raise BrowserNotSelectedError(value)

    def profile_arguments(self, path: Path) -> list[str]:
        """Arguments that make the browser keep its cookies and logins in `path`."""
        if self is Browser.FIREFOX:
            return ["-profile", str(path.absolute())]
        return [f"--user-data-dir={path.absolute()}"]

    def driver(self, arguments: Iterable[str] = ()) -> Driver:
        match self:
            case Browser.CHROME:
                options, create = ChromeOptions(), webdriver.Chrome
            case Browser.EDGE:
                options, create = EdgeOptions(), webdriver.Edge
            case Browser.FIREFOX:
                options, create = FirefoxOptions(), webdriver.Firefox
        for argument in arguments:
            options.add_argument(argument)
        return create(options=options)


class BrowserLogin:
    @staticmethod
    def login(session: DgpSession, driver: Driver) -> None:
        """Log the session in by letting the user log in to DMM in the browser. The browser is closed afterwards."""
        try:
            session.login(BrowserLogin.wait_for_code(driver, session.get_login_url()))
        finally:
            driver.quit()

    @staticmethod
    def wait_for_code(driver: Driver, url: str) -> str:
        """Open the login page, wait for the user to log in, and return the code of the login/success redirect."""
        driver.get(url)
        while True:
            current = urllib.parse.urlparse(driver.current_url)
            if current.netloc == "webdgp-gameplayer.games.dmm.com" and current.path == "/login/success":
                return urllib.parse.parse_qs(current.query)["code"][0]
            time.sleep(0.2)
