import unittest

from lib.dgp_session import DgpAgreementRequiredError, DgpApiError
from lib.game_store import GameAgreement, StoreGame


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def json(self) -> dict:
        return {"result_code": 100, "data": self.data, "error": None}


class FakeSession:
    """Answers like the store does and remembers what has been asked for."""

    def __init__(self, games: list[dict] | None = None, agreements: list[dict] | None = None):
        self.games = games
        self.agreements = agreements or []
        self.requested: list[tuple] = []

    def search(self, keyword: str, adult: bool) -> FakeResponse:
        self.requested.append(("search", keyword, adult))
        return FakeResponse({"list": self.games})

    def game_type(self, product_id: str, floor: str, domain: str, adult: bool) -> FakeResponse:
        self.requested.append(("game_type", product_id, floor, domain, adult))
        return FakeResponse({"game_type": "GCL"})

    def add_my_game(self, product_id: str, game_type: str) -> FakeResponse:
        self.requested.append(("add_my_game", product_id, game_type))
        return FakeResponse({"result": True})

    def agreement(self, product_id: str) -> FakeResponse:
        return FakeResponse({"agreement_list": self.agreements})

    def confirm_agreement(self, product_id: str, game_type: str) -> FakeResponse:
        self.requested.append(("confirm_agreement", product_id, game_type))
        return FakeResponse(None)


class FakeAccount:
    def __init__(self, session: FakeSession):
        self.session = session

    def call(self, request):
        return self.session, request(self.session).json()


def store_game(product_id: str, link: dict) -> dict:
    return {"product_id": product_id, "title": product_id.upper(), "link": link, "floor": "free"}


class TestStoreGame(unittest.TestCase):
    def test_search_leaves_out_browser_games(self):
        games = [
            store_game("client", {"url": "/detail/app-gameplayer.dmm.com/free/client", "page_link_type": "store"}),
            store_game("browser", {"url": "http://www.dmm.com/netgame_s/browser/", "page_link_type": "external"}),
        ]
        found = StoreGame.search(FakeAccount(FakeSession(games)), "c", adult=False)
        self.assertEqual(found, [StoreGame("client", "CLIENT", "free", "app-gameplayer.dmm.com", adult=False)])

    def test_search_without_a_hit(self):
        self.assertEqual(StoreGame.search(FakeAccount(FakeSession(None)), "c", adult=False), [])

    def test_search_adult_games(self):
        session = FakeSession([store_game("client", {"url": "/detail/app-gameplayer.dmm.co.jp/free/client", "page_link_type": "store"})])
        found = StoreGame.search(FakeAccount(session), "c", adult=True)
        self.assertEqual(found, [StoreGame("client", "CLIENT", "free", "app-gameplayer.dmm.co.jp", adult=True)])
        self.assertEqual(session.requested, [("search", "c", True)])

    def test_add_to_my_games(self):
        session = FakeSession()
        StoreGame("client", "CLIENT", "free", "app-gameplayer.dmm.com", adult=False).add_to_my_games(FakeAccount(session))
        self.assertEqual(session.requested, [("game_type", "client", "free", "app-gameplayer.dmm.com", False), ("add_my_game", "client", "GCL")])


class TestGameAgreement(unittest.TestCase):
    def test_fetch(self):
        agreements = [
            {"title": "Second", "agreement": "second", "sort": 1},
            {"title": "First", "agreement": "<div>\r\n  <p>Article 1</p>\r\n  <p>\r\n    Text<br>more\r\n  </p>\r\n</div>", "sort": 0},
        ]
        found = GameAgreement.fetch(FakeAccount(FakeSession(agreements=agreements)), "game")
        self.assertEqual(found, [GameAgreement("First", "Article 1\nText\nmore"), GameAgreement("Second", "second")])

    def test_confirm(self):
        session = FakeSession()
        GameAgreement.confirm(FakeAccount(session), "game", "GCL")
        self.assertEqual(session.requested, [("confirm_agreement", "game", "GCL")])

    def test_agreement_required_error(self):
        error = DgpApiError.from_response({"result_code": 308, "data": None, "error": None})
        self.assertIsInstance(error, DgpAgreementRequiredError)


if __name__ == "__main__":
    unittest.main()
