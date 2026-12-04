import os
from pathlib import Path

import requests
from static.config import UrlConfig
from static.dump import Dump
from windows_pathlib import WindowsPathlib


def get_release_version(default: str) -> str:
    # The launcher must start even when GitHub is unreachable
    try:
        return requests.get(UrlConfig.RELEASE_API, timeout=5).json().get("tag_name", default)
    except Exception:
        return default


class Env(Dump):
    VERSION = "v6.5.0"
    RELEASE_VERSION = get_release_version(VERSION)

    DEVELOP: bool = os.environ.get("ENV") == "DEVELOP"
    APPDATA: Path = Path(os.getenv("APPDATA", default=""))
    HOMEPATH: Path = Path(os.getenv("USERPROFILE", default=""))
    PROGURAM_FILES: Path = Path(os.getenv("PROGRAMFILES", default=""))
    DESKTOP: Path = WindowsPathlib.desktop()

    DEFAULT_DMM_GAME_PLAYER_PROGURAM_FOLDER: Path = PROGURAM_FILES.joinpath("DMMGamePlayer")
    DEFAULT_DMM_GAME_PLAYER_DATA_FOLDER: Path = APPDATA.joinpath("dmmgameplayer5")

    DMM_GAME_PLAYER_HIDDEN_FOLDER: Path = HOMEPATH.joinpath(".DMMGamePlayer")

    SYSTEM_ROOT = Path(os.getenv("SYSTEMROOT", default=""))
    SYSTEM32 = SYSTEM_ROOT.joinpath("System32")
    SCHTASKS = SYSTEM32.joinpath("schtasks.exe")
