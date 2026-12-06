from __future__ import annotations

import getpass
import os
from base64 import b64encode
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WinePrefix:
    """The Windows environment Wine keeps for the user, and where the Windows folders are in it."""

    path: Path

    @classmethod
    def current(cls) -> WinePrefix:
        return cls(Path(os.getenv("WINEPREFIX", Path.home().joinpath(".wine"))))

    def program_files(self) -> Path:
        return self.path.joinpath("drive_c", "Program Files")

    def user_profile(self) -> Path:
        """%USERPROFILE% as a Windows program sees it."""
        return self.path.joinpath("drive_c", "users", getpass.getuser())


class DrmAuthToken:
    """The token a DRM protected game reads when it starts. DMM GAMES PLAYER leaves it in %USERPROFILE%\\.DMMGamePlayer."""

    FOLDER = ".DMMGamePlayer"

    @staticmethod
    def write(user_profile: Path, product_id: str, token: str) -> None:
        path = user_profile.joinpath(DrmAuthToken.FOLDER, b64encode(product_id.encode("utf-8")).decode("utf-8"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(token)
