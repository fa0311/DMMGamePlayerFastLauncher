import json
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import requests
from lib.browser import BrowserLogin
from lib.dgp_session import DgpLoginRequiredError, DgpSession, check_response
from lib.transaction import Transaction
from models.browser_config_data import BrowserConfigData
from models.setting_data import AppConfig
from static.config import DataPathConfig
from static.constant import Constant
from win32 import win32crypt

TOKEN_DESCRIPTION = "DMMGamePlayerFastLauncher"


class AccountNotFoundError(FileNotFoundError):
    def __init__(self, name: str):
        self.name = name
        super().__init__(f"Account {name!r} does not exist")


class AccountTokenEmptyError(Exception):
    """The token file of a FileAccount holds no access token."""

    def __init__(self, name: str):
        self.name = name
        super().__init__(f"Account {name!r} has no access token")


class DmmLoginRequiredError(Exception):
    """The token of a DmmAccount has expired."""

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
    def session(self) -> DgpSession:
        """A session that uses the stored access token."""

    @abstractmethod
    def call(self, request: Callable[[DgpSession], requests.Response]) -> tuple[DgpSession, dict]:
        """Call an API. If the access token has expired, log in again where the account allows it.

        Returns the session that succeeded along with the response.
        """

    def launch_game(self, product_id: str, game_type: str) -> tuple[DgpSession, dict]:
        return self.call(lambda session: session.lunch(product_id, game_type))

    def install_game(self, product_id: str, game_type: str) -> tuple[DgpSession, dict]:
        return self.call(lambda session: session.install(product_id, game_type))

    def my_games(self) -> list[dict]:
        _, response = self.call(lambda session: session.my_games())
        return response["data"]


class DmmAccount(Account):
    """The account that is logged in to DMM GAMES PLAYER. Only DMM GAMES PLAYER can log in to it again."""

    def session(self) -> DgpSession:
        return DgpSession(AppConfig.DATA.dgp_player().token())

    def call(self, request: Callable[[DgpSession], requests.Response]) -> tuple[DgpSession, dict]:
        session = self.session()
        try:
            return session, check_response(request(session).json())
        except DgpLoginRequiredError as e:
            raise DmmLoginRequiredError() from e


@dataclass(frozen=True)
class FileAccount(Account):
    """An account imported into the launcher."""

    name: str

    @property
    def token_path(self) -> Path:
        return DataPathConfig.ACCOUNT.joinpath(self.name).with_suffix(".bytes")

    @property
    def browser_config_path(self) -> Path:
        return DataPathConfig.BROWSER_CONFIG.joinpath(self.name).with_suffix(".json")

    def token(self) -> dict[str, str]:
        """The stored access token. Only the Windows user who stored it can read it."""
        if not self.token_path.exists():
            raise AccountNotFoundError(self.name)
        _, token = win32crypt.CryptUnprotectData(self.token_path.read_bytes())
        return json.loads(token.decode())

    def write_token(self, token: dict[str, str]) -> None:
        self.token_path.write_bytes(win32crypt.CryptProtectData(json.dumps(token).encode(), TOKEN_DESCRIPTION))

    def session(self) -> DgpSession:
        return DgpSession(self.token())

    def browser_config(self) -> BrowserConfigData | None:
        """The browser profile the account logs in with. Accounts imported without "auto refresh" have none."""
        if not self.browser_config_path.exists():
            return None
        return BrowserConfigData.from_path(self.browser_config_path)

    def login(self, browser_config: BrowserConfigData) -> DgpSession:
        """Let the user log in with the browser, and store the new access token."""
        session = DgpSession()
        BrowserLogin.login(session, browser_config.driver())
        self.save(session, browser_config)
        return session

    def save(self, session: DgpSession, browser_config: BrowserConfigData | None = None) -> None:
        with Transaction() as tx:
            tx.track(self.token_path, self.browser_config_path)
            self.write_token(session.actauth)
            if browser_config is not None:
                browser_config.write_path(self.browser_config_path)

    def call(self, request: Callable[[DgpSession], requests.Response]) -> tuple[DgpSession, dict]:
        session = self.session()
        try:
            return session, check_response(request(session).json())
        except DgpLoginRequiredError:
            browser_config = self.browser_config()
            if browser_config is None:
                raise
        session = self.login(browser_config)
        return session, check_response(request(session).json())
