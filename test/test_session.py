import unittest

from lib.DGPSessionBase import DgpApiError, DgpLoginRequiredError, DgpSessionBase, check_response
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


if __name__ == "__main__":
    unittest.main()
