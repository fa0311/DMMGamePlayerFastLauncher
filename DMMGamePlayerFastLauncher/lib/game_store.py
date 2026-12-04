from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser

from lib.dgp_session import DgpSession, check_response


@dataclass(frozen=True)
class StoreGame:
    """A free game of the store of DMM GAMES PLAYER that is installed on a PC."""

    product_id: str
    title: str
    floor: str
    domain: str
    adult: bool

    @classmethod
    def search(cls, session: DgpSession, keyword: str, adult: bool) -> list[StoreGame]:
        """The games whose title matches keyword: the adult ones, or the others.

        Games played in a browser have no page in the store and are left out.
        """
        response = check_response(session.search(keyword, adult).json())
        games = response["data"]["list"] or []
        return [cls.from_response(x, adult) for x in games if x["link"]["page_link_type"] == "store"]

    @classmethod
    def from_response(cls, game: dict, adult: bool) -> StoreGame:
        # /detail/<domain>/<floor>/<product_id>
        _, _, domain, floor, _ = game["link"]["url"].split("/")
        return cls(game["product_id"], game["title"], floor, domain, adult)

    def add_to_my_games(self, session: DgpSession) -> None:
        response = check_response(session.game_type(self.product_id, self.floor, self.domain, self.adult).json())
        check_response(session.add_my_game(self.product_id, response["data"]["game_type"]).json())


@dataclass(frozen=True)
class MyGame:
    """A game of My Games that is installed on a PC."""

    product_id: str
    title: str
    game_type: str

    @classmethod
    def fetch(cls, session: DgpSession) -> list[MyGame]:
        """The games of My Games, without the ones played in a browser."""
        games = check_response(session.my_games().json())["data"]
        return [cls(x["product_id"], x["title"], x["type"]) for x in games if x["is_game_requires_install"]]

    def remove(self, session: DgpSession) -> None:
        check_response(session.remove_my_game(self.product_id, self.game_type).json())


class AgreementText(HTMLParser):
    """Collects the text of the HTML the terms of use come in, one line per piece of text."""

    def __init__(self):
        super().__init__()
        self.lines: list[str] = []

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.lines.append(data.strip())


@dataclass(frozen=True)
class GameAgreement:
    """Terms of use a game has to be agreed to before it can be installed."""

    title: str
    text: str

    @classmethod
    def fetch(cls, session: DgpSession, product_id: str) -> list[GameAgreement]:
        response = check_response(session.agreement(product_id).json())
        agreements = sorted(response["data"]["agreement_list"], key=lambda x: x["sort"])
        return [cls.from_response(x) for x in agreements]

    @classmethod
    def from_response(cls, agreement: dict) -> GameAgreement:
        parser = AgreementText()
        parser.feed(agreement["agreement"])
        return cls(agreement["title"], "\n".join(parser.lines))

    @staticmethod
    def confirm(session: DgpSession, product_id: str, game_type: str) -> None:
        """Agree to the terms of use of the game."""
        check_response(session.confirm_agreement(product_id, game_type).json())
