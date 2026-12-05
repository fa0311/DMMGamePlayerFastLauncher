import sys
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.joinpath("DMMGamePlayerFastLauncher")))

from lib.dgp_session import DgpAgreementRequiredError, DgpApiError
from lib.game_store import GameAgreement, MyGame, StoreGame, StoreGameDetail, StoreSearch


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def json(self) -> dict:
        return {"result_code": 100, "data": self.data, "error": None}


class FakeSession:
    """Answers like the store does and remembers what has been asked for."""

    PAGE = 2

    def __init__(self, games: list[dict] | None = None, agreements: list[dict] | None = None, product: dict | None = None):
        self.games = games
        self.product = product
        self.agreements = agreements or []
        self.requested: list[tuple] = []

    def search(self, keyword: str, adult: bool, page: int) -> FakeResponse:
        self.requested.append(("search", keyword, adult, page))
        games = (self.games or [])[(page - 1) * self.PAGE : page * self.PAGE]
        return FakeResponse({"list": games or None, "total_hit_count": len(self.games or [])})

    def store_product(self, product_id: str, game_type: str) -> FakeResponse:
        return FakeResponse(self.product)

    def store_button(self, product_id: str, game_type: str) -> FakeResponse:
        button = {"download_game_info": {"product_id": product_id, "file_size": 1234}, "is_in_mygame": True}
        return FakeResponse([{"download_game_info": {"product_id": "trial", "file_size": 1}, "is_in_mygame": False}, button])

    def game_type(self, product_id: str, floor: str, domain: str, adult: bool) -> FakeResponse:
        self.requested.append(("game_type", product_id, floor, domain, adult))
        return FakeResponse({"game_type": "GCL"})

    def add_my_game(self, product_id: str, game_type: str) -> FakeResponse:
        self.requested.append(("add_my_game", product_id, game_type))
        return FakeResponse({"result": True})

    def my_games(self) -> FakeResponse:
        return FakeResponse(self.games)

    def remove_my_game(self, product_id: str, game_type: str) -> FakeResponse:
        self.requested.append(("remove_my_game", product_id, game_type))
        return FakeResponse({"result": True})

    def agreement(self, product_id: str) -> FakeResponse:
        return FakeResponse({"agreement_list": self.agreements})

    def confirm_agreement(self, product_id: str, game_type: str) -> FakeResponse:
        self.requested.append(("confirm_agreement", product_id, game_type))
        return FakeResponse(None)


STORE = {"url": "/detail/app-gameplayer.dmm.com/free/client", "page_link_type": "store"}
BROWSER = {"url": "http://www.dmm.com/netgame_s/browser/", "page_link_type": "external"}
CLIENT = StoreGame("client", "CLIENT", "free", "app-gameplayer.dmm.com", adult=False, genre="RPG", maker="MAKER")


def store_game(product_id: str, link: dict) -> dict:
    return {"product_id": product_id, "title": product_id.upper(), "link": link, "floor": "free", "genre": "RPG", "maker": "MAKER"}


class TestStoreSearch(unittest.TestCase):
    def test_leaves_out_browser_games(self):
        found = StoreSearch.all(FakeSession([store_game("client", STORE), store_game("browser", BROWSER)]), "c", adult=False)
        self.assertEqual(found, [CLIENT])

    def test_without_a_hit(self):
        self.assertEqual(StoreSearch.all(FakeSession(None), "c", adult=False), [])

    def test_adult_games(self):
        session = FakeSession([store_game("client", {"url": "/detail/app-gameplayer.dmm.co.jp/free/client", "page_link_type": "store"})])
        found = StoreSearch.all(session, "c", adult=True)
        self.assertEqual(found, [StoreGame("client", "CLIENT", "free", "app-gameplayer.dmm.co.jp", adult=True, genre="RPG", maker="MAKER")])
        self.assertEqual(session.requested, [("search", "c", True, 1)])

    def test_reads_one_page_at_a_time(self):
        search = StoreSearch(FakeSession([store_game(x, STORE) for x in ("a", "b", "c")]), "", adult=False)
        search.next_page()
        self.assertEqual([x.product_id for x in search.games], ["a", "b"])
        self.assertTrue(search.has_more())
        search.next_page()
        self.assertEqual([x.product_id for x in search.games], ["a", "b", "c"])
        self.assertFalse(search.has_more())

    def test_browser_games_count_as_read(self):
        search = StoreSearch(FakeSession([store_game("a", BROWSER), store_game("b", BROWSER)]), "", adult=False)
        search.next_page()
        self.assertEqual(search.games, [])
        self.assertFalse(search.has_more())

    def test_all_reads_every_page(self):
        found = StoreSearch.all(FakeSession([store_game(x, STORE) for x in ("a", "b", "c")]), "", adult=False)
        self.assertEqual([x.product_id for x in found], ["a", "b", "c"])


class TestStoreGame(unittest.TestCase):
    def test_add_to_my_games(self):
        session = FakeSession()
        CLIENT.add_to_my_games(session)
        self.assertEqual(session.requested, [("game_type", "client", "free", "app-gameplayer.dmm.com", False), ("add_my_game", "client", "GCL")])


class TestStoreGameDetail(unittest.TestCase):
    PRODUCT = {
        "content_text": "first<br><br>second",
        "captions": ["needs 3.0GB"],
        "link_tables": [{"disp_key": "Genre", "disp_items": [{"disp_value": "RPG"}, {"disp_value": "Action"}]}],
        "specs": [{"target_os": "Windows", "spec_html": "CPU: any<br>Memory: 4GB"}],
        "gallery_images": [{"thumbnail_url": "https://pics/small.jpg", "image_url": "https://pics/large.jpg"}],
    }

    def test_fetch(self):
        detail = StoreGameDetail.fetch(FakeSession(product=self.PRODUCT), CLIENT)
        self.assertEqual(detail.game_type, "GCL")
        self.assertEqual(detail.description, "first\nsecond")
        self.assertEqual(detail.notes, ["needs 3.0GB"])
        self.assertEqual(detail.facts, [("Genre", "RPG, Action")])
        self.assertEqual(detail.requirements, [("Windows", "CPU: any\nMemory: 4GB")])
        self.assertEqual(detail.pictures, ["https://pics/large.jpg"])
        self.assertEqual(detail.size, 1234)
        self.assertTrue(detail.in_my_games)

    def test_fetch_a_page_with_nothing_on_it(self):
        product = dict.fromkeys(self.PRODUCT)
        detail = StoreGameDetail.fetch(FakeSession(product=product), CLIENT)
        self.assertEqual((detail.description, detail.notes, detail.facts, detail.requirements, detail.pictures), ("", [], [], [], []))

    def test_add_to_my_games(self):
        session = FakeSession(product=self.PRODUCT)
        StoreGameDetail.fetch(session, CLIENT).add_to_my_games(session)
        self.assertEqual(session.requested[-1], ("add_my_game", "client", "GCL"))


class TestMyGame(unittest.TestCase):
    def test_fetch_leaves_out_browser_games(self):
        games = [
            {"product_id": "client", "title": "CLIENT", "type": "GCL", "is_game_requires_install": True},
            {"product_id": "browser", "title": "BROWSER", "type": "GBROWSER", "is_game_requires_install": False},
        ]
        self.assertEqual(MyGame.fetch(FakeSession(games)), [MyGame("client", "CLIENT", "GCL")])

    def test_remove(self):
        session = FakeSession()
        MyGame("client", "CLIENT", "GCL").remove(session)
        self.assertEqual(session.requested, [("remove_my_game", "client", "GCL")])


class TestGameAgreement(unittest.TestCase):
    def test_fetch(self):
        agreements = [
            {"title": "Second", "agreement": "second", "sort": 1},
            {"title": "First", "agreement": "<div>\r\n  <p>Article 1</p>\r\n  <p>\r\n    Text<br>more\r\n  </p>\r\n</div>", "sort": 0},
        ]
        found = GameAgreement.fetch(FakeSession(agreements=agreements), "game")
        self.assertEqual(found, [GameAgreement("First", "Article 1\nText\nmore"), GameAgreement("Second", "second")])

    def test_confirm(self):
        session = FakeSession()
        GameAgreement.confirm(session, "game", "GCL")
        self.assertEqual(session.requested, [("confirm_agreement", "game", "GCL")])

    def test_agreement_required_error(self):
        error = DgpApiError.from_response({"result_code": 308, "data": None, "error": None})
        self.assertIsInstance(error, DgpAgreementRequiredError)


if __name__ == "__main__":
    unittest.main()
