import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import requests
from lib.browser import BrowserLogin
from lib.dgp_session import DgpLoginRequiredError, DgpSession, check_response
from lib.operating_system import OperatingSystem
from lib.transaction import Transaction
from models.browser_config_data import BrowserConfigData
from static.config import DataPathConfig


class AccountNotFoundError(FileNotFoundError):
    def __init__(self, name: str):
        self.name = name
        super().__init__(f"Account {name!r} does not exist")


class AccountTokenEmptyError(Exception):
    """The token file of an account holds no access token."""

    def __init__(self, name: str):
        self.name = name
        super().__init__(f"Account {name!r} has no access token")


@dataclass(frozen=True)
class Account:
    """A DMM account imported into the launcher: where its access token is kept, and how it logs in again."""

    name: str

    @staticmethod
    def names() -> list[str]:
        """The names of the accounts that have been imported."""
        return [x.stem for x in DataPathConfig.ACCOUNT.iterdir() if x.suffix == ".bytes"]

    @property
    def token_path(self) -> Path:
        return DataPathConfig.ACCOUNT.joinpath(self.name).with_suffix(".bytes")

    @property
    def browser_config_path(self) -> Path:
        return DataPathConfig.BROWSER_CONFIG.joinpath(self.name).with_suffix(".json")

    def token(self) -> dict[str, str]:
        """The stored access token. Only the user who stored it can read it."""
        if not self.token_path.exists():
            raise AccountNotFoundError(self.name)
        return json.loads(OperatingSystem.current().unprotect(self.token_path.read_bytes()).decode())

    def write_token(self, token: dict[str, str]) -> None:
        # A new file can only be read by the user
        self.token_path.touch(mode=0o600)
        self.token_path.write_bytes(OperatingSystem.current().protect(json.dumps(token).encode()))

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
        """Call an API. If the access token has expired, log in again with the browser of the account, if it has one.

        Returns the session that succeeded along with the response.
        """
        session = self.session()
        try:
            return session, check_response(request(session).json())
        except DgpLoginRequiredError:
            browser_config = self.browser_config()
            if browser_config is None:
                raise
        session = self.login(browser_config)
        return session, check_response(request(session).json())

    def launch_game(self, product_id: str, game_type: str) -> tuple[DgpSession, dict]:
        return self.call(lambda session: session.lunch(product_id, game_type))

    def valid_session(self) -> DgpSession:
        """A session whose access token has just been accepted."""
        session, _ = self.call(lambda session: session.post_dgp(session.USER_INFO))
        return session
