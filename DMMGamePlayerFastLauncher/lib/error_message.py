"""What to tell the user about an error.

Errors carry data and a plain message; the wording in the user's language is chosen here,
so that the modules raising them do not depend on the UI (cli.py runs without it).
"""

from functools import singledispatch

import i18n
from dmmgameplayer.browser import BrowserNotSelectedError
from dmmgameplayer.dgp_session import DgpDeviceCheckError, DgpLoginRequiredError
from dmmgameplayer.installed_games import DgpGameAlreadyInstalledError, DgpGameFolderNotFoundError, DgpGameNotInstalledError
from lib.account import AccountNotFoundError, AccountTokenEmptyError
from lib.dgp_player import DgpTokenNotFoundError, DMMAlreadyRunningException
from lib.operating_system import AdminRunError


@singledispatch
def error_message(error: Exception) -> str:
    return str(error)


@error_message.register
def _(error: DgpLoginRequiredError) -> str:
    return i18n.t("app.lib.login_required") + "\n" + str(error)


@error_message.register
def _(error: DgpDeviceCheckError) -> str:
    return i18n.t("app.lib.device_auth_required") + "\n" + str(error)


@error_message.register
def _(error: DgpGameNotInstalledError) -> str:
    return i18n.t("app.lib.game_not_installed", product_id=error.product_id)


@error_message.register
def _(error: DgpGameFolderNotFoundError) -> str:
    return i18n.t("app.lib.game_folder_not_found", product_id=error.product_id, path=error.path)


@error_message.register
def _(error: DgpGameAlreadyInstalledError) -> str:
    return i18n.t("app.lib.game_already_installed", product_id=error.product_id)


@error_message.register
def _(error: DMMAlreadyRunningException) -> str:
    return i18n.t("app.lib.dmm_already_running")


@error_message.register
def _(error: AdminRunError) -> str:
    return i18n.t("app.lib.admin_run_error", code=error.code)


@error_message.register
def _(error: AccountNotFoundError) -> str:
    return i18n.t("app.lib.account_not_found", name=error.name)


@error_message.register
def _(error: AccountTokenEmptyError) -> str:
    return i18n.t("app.launch.export_error")


@error_message.register
def _(error: DgpTokenNotFoundError) -> str:
    return i18n.t("app.launch.import_error")


@error_message.register
def _(error: BrowserNotSelectedError) -> str:
    return i18n.t("app.account.browser_not_selected")
