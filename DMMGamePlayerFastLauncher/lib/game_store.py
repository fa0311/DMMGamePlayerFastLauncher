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
    genre: str
    maker: str

    @classmethod
    def from_response(cls, game: dict, adult: bool) -> StoreGame:
        # /detail/<domain>/<floor>/<product_id>
        _, _, domain, floor, _ = game["link"]["url"].split("/")
        return cls(game["product_id"], game["title"], floor, domain, adult, game["genre"], game["maker"])

    def game_type(self, session: DgpSession) -> str:
        response = check_response(session.game_type(self.product_id, self.floor, self.domain, self.adult).json())
        return response["data"]["game_type"]

    def add_to_my_games(self, session: DgpSession) -> None:
        check_response(session.add_my_game(self.product_id, self.game_type(session)).json())


class StoreSearch:
    """The free games of the store whose title matches a keyword, read one page at a time.

    Games played in a browser have no page in the store and are left out.
    """

    session: DgpSession
    keyword: str
    adult: bool
    games: list[StoreGame]
    page: int
    seen: int
    total: int

    def __init__(self, session: DgpSession, keyword: str, adult: bool):
        self.session = session
        self.keyword = keyword
        self.adult = adult
        self.games = []
        self.page = 0
        self.seen = 0
        self.total = 0

    @classmethod
    def all(cls, session: DgpSession, keyword: str, adult: bool) -> list[StoreGame]:
        search = cls(session, keyword, adult)
        search.next_page()
        while search.has_more():
            search.next_page()
        return search.games

    def next_page(self) -> None:
        self.page += 1
        data = check_response(self.session.search(self.keyword, self.adult, self.page).json())["data"]
        games = data["list"] or []
        self.games += [StoreGame.from_response(x, self.adult) for x in games if x["link"]["page_link_type"] == "store"]
        self.seen += len(games)
        # A page without a game ends the search, whatever the number of hits says
        self.total = data["total_hit_count"] if games else self.seen

    def has_more(self) -> bool:
        return self.seen < self.total


@dataclass(frozen=True)
class StoreGameDetail:
    """What the page of a game in the store says about it."""

    game: StoreGame
    game_type: str
    description: str
    notes: list[str]
    facts: list[tuple[str, str]]
    requirements: list[tuple[str, str]]
    pictures: list[str]
    size: int
    in_my_games: bool

    @classmethod
    def fetch(cls, session: DgpSession, game: StoreGame) -> StoreGameDetail:
        game_type = game.game_type(session)
        product = check_response(session.store_product(game.product_id, game_type).json())["data"]
        buttons = check_response(session.store_button(game.product_id, game_type).json())["data"]
        button = next(x for x in buttons if x["download_game_info"]["product_id"] == game.product_id)
        return cls(
            game=game,
            game_type=game_type,
            description=HtmlText.of(product["content_text"] or ""),
            notes=product["captions"] or [],
            facts=[(x["disp_key"], ", ".join(y["disp_value"] for y in x["disp_items"])) for x in product["link_tables"] or []],
            requirements=[(x["target_os"], HtmlText.of(x["spec_html"])) for x in product["specs"] or []],
            pictures=[x["image_url"] for x in product["gallery_images"] or []],
            size=button["download_game_info"]["file_size"],
            in_my_games=button["is_in_mygame"],
        )

    def add_to_my_games(self, session: DgpSession) -> None:
        check_response(session.add_my_game(self.game.product_id, self.game_type).json())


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


class HtmlText(HTMLParser):
    """Collects the text of the HTML the store writes its texts in, one line per piece of text."""

    def __init__(self):
        super().__init__()
        self.lines: list[str] = []

    @classmethod
    def of(cls, html: str) -> str:
        parser = cls()
        parser.feed(html)
        return "\n".join(parser.lines)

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
        return cls(agreement["title"], HtmlText.of(agreement["agreement"]))

    @staticmethod
    def confirm(session: DgpSession, product_id: str, game_type: str) -> None:
        """Agree to the terms of use of the game."""
        check_response(session.confirm_agreement(product_id, game_type).json())
