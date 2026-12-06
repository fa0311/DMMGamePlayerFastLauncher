"""Install, update and launch the games of DMM GAMES without DMM GAMES PLAYER.

DMMClient is the way in. Logging in with a browser (dmmgameplayer.browser.BrowserLogin) needs the `browser` extra.
"""

from dmmgameplayer.client import DMMClient, FileTokenStore, LaunchInfo, TokenStore
from dmmgameplayer.dgp_session import (
    Device,
    DgpAgreementRequiredError,
    DgpApiError,
    DgpDeviceCheckError,
    DgpLoginRequiredError,
    DgpSession,
)
from dmmgameplayer.game_files import UpdatePhase, UpdateProgress
from dmmgameplayer.game_install import PrefixProgramRunner, ProgramRunner
from dmmgameplayer.game_store import GameAgreement, MyGame, StoreGame
from dmmgameplayer.installed_games import (
    DgpGameAlreadyInstalledError,
    DgpGameNotInstalledError,
    InstalledGame,
    InstalledGames,
)
from dmmgameplayer.login import Login, LoginRedirect

__all__ = [
    "DMMClient",
    "Device",
    "DgpAgreementRequiredError",
    "DgpApiError",
    "DgpDeviceCheckError",
    "DgpGameAlreadyInstalledError",
    "DgpGameNotInstalledError",
    "DgpLoginRequiredError",
    "DgpSession",
    "FileTokenStore",
    "GameAgreement",
    "InstalledGame",
    "InstalledGames",
    "LaunchInfo",
    "Login",
    "LoginRedirect",
    "MyGame",
    "PrefixProgramRunner",
    "ProgramRunner",
    "StoreGame",
    "TokenStore",
    "UpdatePhase",
    "UpdateProgress",
]
