import time
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from dmmgameplayer.login import Login, LoginRedirect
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


@dataclass(frozen=True)
class BrowserLogin(Login):
    """Logs in with a browser of the PC. The browser is started with arguments, watched until the user has logged in, and closed."""

    browser: Browser
    arguments: list[str]

    INTERVAL = 0.2

    def code(self, url: str) -> str:
        driver = self.browser.driver(self.arguments)
        try:
            driver.get(url)
            while True:
                code = LoginRedirect.code(driver.current_url)
                if code is not None:
                    return code
                time.sleep(self.INTERVAL)
        finally:
            driver.quit()
