from __future__ import annotations

import getpass
import os
from base64 import b64encode
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WinePrefix:
    """The Windows environment Wine or Proton keeps for the user, and where the Windows folders are in it."""

    path: Path
    # The Windows user the programs run as
    user: str

    PROTON_USER = "steamuser"

    @classmethod
    def current(cls) -> WinePrefix:
        """The prefix the games run in: the one of Proton when DGP_PROTON says the games are started with it, else the one of Wine."""
        if "DGP_PROTON" in os.environ:
            return cls.of_proton()
        return cls.of_wine()

    @classmethod
    def of_wine(cls) -> WinePrefix:
        return cls(Path(os.getenv("WINEPREFIX", Path.home().joinpath(".wine"))), getpass.getuser())

    @classmethod
    def of_proton(cls) -> WinePrefix:
        """The prefix dgp-proton starts the games in. Proton keeps it in STEAM_COMPAT_DATA_PATH, for a user of its own."""
        data = Path(os.getenv("STEAM_COMPAT_DATA_PATH", Path.home().joinpath(".dmmgameplayerfastlauncher", "proton")))
        return cls(data.joinpath("pfx"), cls.PROTON_USER)

    def program_files(self) -> Path:
        return self.path.joinpath("drive_c", "Program Files")

    def user_profile(self) -> Path:
        """%USERPROFILE% as a Windows program sees it."""
        return self.path.joinpath("drive_c", "users", self.user)


class DrmAuthToken:
    """The token a DRM protected game reads when it starts. DMM GAMES PLAYER leaves it in %USERPROFILE%\\.DMMGamePlayer."""

    FOLDER = ".DMMGamePlayer"

    @staticmethod
    def write(user_profile: Path, product_id: str, token: str) -> None:
        path = user_profile.joinpath(DrmAuthToken.FOLDER, b64encode(product_id.encode("utf-8")).decode("utf-8"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(token)
