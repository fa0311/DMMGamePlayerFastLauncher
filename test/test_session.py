import unittest

from lib.DGPSessionBase import DgpSessionBase
from static.dgp_version import DGP5_ELECTRON_VERSION, DGP5_VERSION


class TestHeaders(unittest.TestCase):
    def test_client_version(self):
        headers = DgpSessionBase().get_headers()
        self.assertEqual(headers["Client-Version"], DGP5_VERSION)
        self.assertEqual(headers["User-Agent"], f"DMMGamePlayer5-Win/{DGP5_VERSION} Electron/{DGP5_ELECTRON_VERSION}")


if __name__ == "__main__":
    unittest.main()
