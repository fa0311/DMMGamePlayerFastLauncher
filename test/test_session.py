import tempfile
import unittest
from pathlib import Path

from lib.DGPSessionBase import DgpApiError, DgpConfigNotFoundError, DgpGameNotInstalledError, DgpLoginRequiredError, DgpSessionBase, check_response
from static.dgp_version import DGP5_ELECTRON_VERSION, DGP5_VERSION


class TestHeaders(unittest.TestCase):
    def test_client_version(self):
        headers = DgpSessionBase().get_headers()
        self.assertEqual(headers["Client-Version"], DGP5_VERSION)
        self.assertEqual(headers["User-Agent"], f"DMMGamePlayer5-Win/{DGP5_VERSION} Electron/{DGP5_ELECTRON_VERSION}")


class TestCheckResponse(unittest.TestCase):
    def test_success(self):
        response = {"result_code": 100, "data": {}, "error": None}
        self.assertIs(check_response(response), response)

    def test_error_without_message(self):
        with self.assertRaises(DgpApiError) as e:
            check_response({"result_code": 900, "data": None, "error": None})
        self.assertEqual(str(e.exception), "None (result_code: 900)")

    def test_login_required(self):
        with self.assertRaises(DgpLoginRequiredError) as e:
            check_response({"result_code": 203, "data": None, "error": None})
        self.assertIn("(result_code: 203)", str(e.exception))


class TestConfig(unittest.TestCase):
    def test_config_not_found(self):
        session = DgpSessionBase()
        with tempfile.TemporaryDirectory() as tmp:
            session.DGP5_DATA_PATH = Path(tmp)
            with self.assertRaises(DgpConfigNotFoundError) as e:
                session.get_config()
            self.assertEqual(e.exception.path, Path(tmp).joinpath("dmmgame.cnf"))

    def test_find_game(self):
        game = {"productId": "a", "gameType": "GCL"}
        config = {"contents": [{"productId": "b", "gameType": "GCL"}, game]}
        self.assertIs(DgpSessionBase.find_game(config, "a"), game)

    def test_game_not_installed(self):
        with self.assertRaises(DgpGameNotInstalledError) as e:
            DgpSessionBase.find_game({"contents": []}, "a")
        self.assertEqual(e.exception.product_id, "a")


if __name__ == "__main__":
    unittest.main()
