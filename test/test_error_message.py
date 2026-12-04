import unittest

from lib.account import AccountTokenEmptyError
from lib.dgp_player import DgpGameNotInstalledError, DgpTokenNotFoundError
from lib.dgp_session import DgpApiError, DgpLoginRequiredError
from lib.error_message import error_message
from lib.game_install import GameInstallerRequiredError


class TestErrorMessage(unittest.TestCase):
    def test_unregistered_error(self):
        self.assertEqual(error_message(ValueError("x")), "x")

    def test_registered_error(self):
        self.assertEqual(error_message(DgpGameNotInstalledError("game")), "app.lib.game_not_installed")

    def test_install_errors(self):
        self.assertEqual(error_message(GameInstallerRequiredError("game")), "app.lib.game_installer_required")

    def test_launcher_token_errors(self):
        self.assertEqual(error_message(AccountTokenEmptyError("main")), "app.launch.export_error")
        self.assertEqual(error_message(DgpTokenNotFoundError()), "app.launch.import_error")
        self.assertEqual(str(AccountTokenEmptyError("main")), "Account 'main' has no access token")

    def test_subclass_of_api_error(self):
        response = {"result_code": 203, "data": None, "error": None}
        self.assertEqual(error_message(DgpLoginRequiredError(response)), "app.lib.login_required\nNone (result_code: 203)")
        self.assertEqual(error_message(DgpApiError(response)), "None (result_code: 203)")


if __name__ == "__main__":
    unittest.main()
