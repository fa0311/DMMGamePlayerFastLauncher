import tempfile
import unittest
from pathlib import Path

from lib.game_files import UpdateProgress
from lib.game_manifest import AgreementDeclinedError, GameManifest, ManifestAction, ManifestGame, ManifestStep
from lib.installed_games import InstalledGames
from test_game_files import FakeResponse
from test_game_install import FakeRunner, InstallSession, install_session


def response(result_code: int, data=None) -> FakeResponse:
    fake = FakeResponse(b"")
    fake.json = lambda: {"result_code": result_code, "data": data, "error": None}
    return fake


class ManifestSession(InstallSession):
    """An account with its My Games, of which `unagreed` still need their terms of use agreed to."""

    def __init__(self, my_games: list[str], unagreed: list[str]):
        super().__init__()
        self.install_data = install_session().install_data
        self.games = my_games
        self.unagreed = unagreed
        self.age_verified = False

    def verify_age(self) -> None:
        self.age_verified = True

    def my_games(self):
        return response(100, [{"product_id": x} for x in self.games])

    def add_my_game(self, product_id: str, game_type: str):
        self.games.append(product_id)
        return response(100, {"result": True})

    def install(self, product_id: str, game_type: str):
        if product_id not in self.games:
            return response(314)
        if product_id in self.unagreed:
            return response(308)
        return super().install(product_id, game_type)

    def agreement(self, product_id: str):
        return response(100, {"agreement_list": [{"title": "Terms", "agreement": "<p>text</p>", "sort": 0}]})

    def confirm_agreement(self, product_id: str, game_type: str):
        self.unagreed.remove(product_id)
        return response(100)


class TestGameManifest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.installed = InstalledGames(self.base.joinpath("data", "dmmgame.cnf"))
        self.asked: list[str] = []

    def apply(self, session: ManifestSession, *games: ManifestGame, agree: bool = True) -> list[ManifestStep]:
        def answer(game, agreements) -> bool:
            self.asked.append(game.product_id)
            return agree

        manifest = GameManifest(self.base.joinpath("games"), list(games))
        return list(manifest.apply(session, self.installed, FakeRunner(self.base), answer, UpdateProgress()))

    def test_load(self):
        path = self.base.joinpath("games.yml")
        path.write_text("directory: /games\ngames:\n  - product_id: a\n  - product_id: b\n    game_type: ACL\n    agree_to_terms: true\n")
        manifest = GameManifest.load(path)
        self.assertEqual(manifest, GameManifest(Path("/games"), [ManifestGame("a", "GCL", False), ManifestGame("b", "ACL", True)]))

    def test_installs_a_game_of_my_games(self):
        steps = self.apply(ManifestSession(["game"], []), ManifestGame("game", "GCL", False))
        self.assertEqual(steps, [ManifestStep("game", ManifestAction.INSTALLED, "1.2.3")])
        self.assertTrue(self.base.joinpath("games", "Game", "game.exe").exists())
        self.assertEqual(self.installed.config()["contents"][0]["detail"]["path"], str(self.base.joinpath("games", "Game")))

    def test_applying_twice_changes_nothing(self):
        session = ManifestSession(["game"], [])
        self.apply(session, ManifestGame("game", "GCL", False))
        session.requested.clear()
        steps = self.apply(session, ManifestGame("game", "GCL", False))
        self.assertEqual(steps, [ManifestStep("game", ManifestAction.UP_TO_DATE, "1.2.3")])
        self.assertEqual(session.requested, [])

    def test_updates_an_installed_game(self):
        session = ManifestSession(["game"], [])
        self.apply(session, ManifestGame("game", "GCL", False))
        session.install_data["latest_version"] = "2.0.0"
        session.contents["https://cdn/product/game.exe"] = b"newer"
        session.lists["/list"] = {"/game.exe": b"newer"}
        steps = self.apply(session, ManifestGame("game", "GCL", False))
        self.assertEqual(steps, [ManifestStep("game", ManifestAction.UPDATED, "2.0.0")])
        self.assertEqual(self.base.joinpath("games", "Game", "game.exe").read_bytes(), b"newer")
        self.assertEqual(self.installed.config()["contents"][0]["detail"]["version"], "2.0.0")

    def test_adds_to_my_games_and_asks_about_the_terms(self):
        steps = self.apply(ManifestSession([], ["game"]), ManifestGame("game", "GCL", False))
        self.assertEqual([x.action for x in steps], [ManifestAction.ADDED, ManifestAction.AGREED, ManifestAction.INSTALLED])
        self.assertEqual(self.asked, ["game"])

    def test_declared_agreement_is_not_asked_about(self):
        steps = self.apply(ManifestSession(["game"], ["game"]), ManifestGame("game", "GCL", True), agree=False)
        self.assertEqual([x.action for x in steps], [ManifestAction.AGREED, ManifestAction.INSTALLED])
        self.assertEqual(self.asked, [])

    def test_declined_terms(self):
        with self.assertRaises(AgreementDeclinedError) as e:
            self.apply(ManifestSession(["game"], ["game"]), ManifestGame("game", "GCL", False), agree=False)
        self.assertEqual(e.exception.product_id, "game")
        self.assertFalse(self.installed.is_installed("game"))

    def test_adult_game_verifies_the_age(self):
        general, adult = ManifestSession(["game"], []), ManifestSession(["game"], [])
        self.apply(general, ManifestGame("game", "GCL", False))
        self.installed.path.unlink()
        self.apply(adult, ManifestGame("game", "ACL", False))
        self.assertEqual((general.age_verified, adult.age_verified), (False, True))


if __name__ == "__main__":
    unittest.main()
