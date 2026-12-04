import unittest

from lib.dgp_session import DgpApiError, DgpLoginRequiredError, DgpSession, UnknownGameTypeError, check_response
from static.dgp_version import DGP5_ELECTRON_VERSION, DGP5_VERSION


class TestHeaders(unittest.TestCase):
    def test_client_version(self):
        headers = DgpSession().get_headers()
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


class TestLaunchUrl(unittest.TestCase):
    def test_known_game_type(self):
        self.assertEqual(DgpSession().get_launch_url("GCL"), DgpSession.LAUNCH_CL)
        self.assertEqual(DgpSession().get_launch_url("GMAIN"), DgpSession.LAUNCH_PKG)

    def test_unknown_game_type(self):
        with self.assertRaises(UnknownGameTypeError) as e:
            DgpSession().get_launch_url("X")
        self.assertEqual(e.exception.game_type, "X")


class TestInstallUrl(unittest.TestCase):
    def test_known_game_type(self):
        self.assertEqual(DgpSession().get_install_url("GCL"), DgpSession.INSTALL_CL)
        self.assertEqual(DgpSession().get_install_url("GMAIN"), DgpSession.INSTALL_PKG)

    def test_unknown_game_type(self):
        with self.assertRaises(UnknownGameTypeError):
            DgpSession().get_install_url("X")


if __name__ == "__main__":
    unittest.main()
