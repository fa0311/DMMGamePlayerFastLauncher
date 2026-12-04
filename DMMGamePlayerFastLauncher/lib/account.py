from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from tkinter import StringVar
from typing import Optional

from lib.browser import Browser, browser_login
from lib.DGPSessionWrap import DgpSessionWrap
from lib.transaction import Transaction
from models.shortcut_data import BrowserConfigData
from static.config import DataPathConfig
from static.constant import Constant


class AccountNotFoundError(FileNotFoundError):
    def __init__(self, name: str):
        self.name = name
        super().__init__(f"Account {name!r} does not exist")


class DmmLoginRequiredError(Exception):
    """DMM GAMES PLAYER itself is logged out. Only DMM GAMES PLAYER can log in to it again."""

    def __init__(self):
        super().__init__("DMM GAMES PLAYER is logged out")


class Account(ABC):
    """Where the access token of a DMM account is kept."""

    @staticmethod
    def from_name(name: str) -> "Account":
        if name == Constant.ALWAYS_EXTRACT_FROM_DMM:
            return DmmAccount()
        return FileAccount(name)

    @abstractmethod
    def session(self) -> DgpSessionWrap:
        """A session that uses the stored access token."""

    @abstractmethod
    def login(self) -> DgpSessionWrap:
        """Get and store a new access token after the stored one has expired."""


class DmmAccount(Account):
    """The account that is logged in to DMM GAMES PLAYER."""

    def session(self) -> DgpSessionWrap:
        return DgpSessionWrap.read_dgp()

    def login(self) -> DgpSessionWrap:
        raise DmmLoginRequiredError()


@dataclass(frozen=True)
class FileAccount(Account):
    """An account imported into the launcher. It logs in with a browser profile of its own."""

    # Used for accounts imported without a browser. Edge is installed on every supported Windows.
    DEFAULT_BROWSER = Browser.EDGE

    name: str

    @property
    def token_path(self) -> Path:
        return DataPathConfig.ACCOUNT.joinpath(self.name).with_suffix(".bytes")

    @property
    def browser_config_path(self) -> Path:
        return DataPathConfig.BROWSER_CONFIG.joinpath(self.name).with_suffix(".json")

    def session(self) -> DgpSessionWrap:
        if not self.token_path.exists():
            raise AccountNotFoundError(self.name)
        return DgpSessionWrap.read_cookies(self.token_path)

    def browser_config(self) -> BrowserConfigData:
        if self.browser_config_path.exists():
            return BrowserConfigData.from_path(self.browser_config_path)
        return BrowserConfigData(browser=StringVar(value=self.DEFAULT_BROWSER.value))

    def login(self) -> DgpSessionWrap:
        browser_config = self.browser_config()
        session = DgpSessionWrap()
        browser_login(session, browser_config.driver())
        self.save(session, browser_config)
        return session

    def save(self, session: DgpSessionWrap, browser_config: Optional[BrowserConfigData] = None) -> None:
        """Store the token, and the browser profile to log in with next time."""
        with Transaction() as tx:
            tx.track(self.token_path, self.browser_config_path)
            session.write_bytes(str(self.token_path))
            if browser_config is not None:
                browser_config.write_path(self.browser_config_path)
