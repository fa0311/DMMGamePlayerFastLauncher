"""What to tell the user about an error.

Errors carry data and a plain message; the wording in the user's language is chosen here,
so that the modules raising them do not depend on the UI (cli.py runs without it).
"""

from functools import singledispatch

import i18n
from lib.DGPSessionBase import DgpConfigNotFoundError, DgpDeviceCheckError, DgpGameNotInstalledError, DgpLoginRequiredError, DMMAlreadyRunningException
from lib.process_manager import AdminRunError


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
def _(error: DgpConfigNotFoundError) -> str:
    return i18n.t("app.lib.dgp_config_not_found")


@error_message.register
def _(error: DgpGameNotInstalledError) -> str:
    return i18n.t("app.lib.game_not_installed", product_id=error.product_id)


@error_message.register
def _(error: DMMAlreadyRunningException) -> str:
    return i18n.t("app.lib.dmm_already_running")


@error_message.register
def _(error: AdminRunError) -> str:
    return i18n.t("app.lib.admin_run_error", code=error.code)
