from __future__ import annotations

import urllib.parse
from abc import ABC, abstractmethod


class Login(ABC):
    """How the user logs in to DMM. DMM GAMES PLAYER shows the login page of DMM in a window of its own."""

    @abstractmethod
    def code(self, url: str) -> str:
        """Let the user log in on the page at url, and return the code of the page DMM sends them to afterwards.

        LoginRedirect.code() reads the code out of the address of that page.
        """


class LoginRedirect:
    """The page DMM sends the browser to once the user has logged in: login/success?code=..."""

    HOST = "webdgp-gameplayer.games.dmm.com"
    PATH = "/login/success"

    @classmethod
    def code(cls, url: str) -> str | None:
        """The code of the login, if url is the page of a finished login."""
        address = urllib.parse.urlparse(url)
        if address.netloc != cls.HOST or address.path != cls.PATH:
            return None
        return urllib.parse.parse_qs(address.query)["code"][0]
