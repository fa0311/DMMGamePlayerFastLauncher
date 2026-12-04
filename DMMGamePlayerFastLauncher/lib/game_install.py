from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from lib.account import Account
from lib.dgp_session import DgpSession
from lib.game_files import GameFiles, UpdateProgress


class GameInstallerRequiredError(Exception):
    """The game comes with an installer or external modules, which only DMM GAMES PLAYER runs."""

    def __init__(self, product_id: str):
        self.product_id = product_id
        super().__init__(f"{product_id} needs an installer")


@dataclass(frozen=True)
class GameInstall:
    """A game of My Games that is to be installed, as the install API describes its latest version."""

    session: DgpSession
    product_id: str
    game_type: str
    install: dict

    @classmethod
    def fetch(cls, account: Account, product_id: str, game_type: str) -> GameInstall:
        session, response = account.install_game(product_id, game_type)
        install = response["data"]
        if install["has_installer"] or install["has_modules"]:
            raise GameInstallerRequiredError(product_id)
        return cls(session, product_id, game_type, install)

    def directory(self, base: Path) -> Path:
        """The folder of the game inside base, named as DMM GAMES PLAYER names it."""
        return base.joinpath(self.install["install_dir"])

    def download(self, base: Path, progress: UpdateProgress | None = None) -> None:
        files = GameFiles.fetch(self.session, self.install["sign"], self.install["file_list_url"])
        files.update(self.directory(base), progress=progress)

    def content(self, base: Path) -> dict:
        """The entry DMM GAMES PLAYER writes to dmmgame.cnf once it has installed the game."""
        return {
            "productId": self.product_id,
            "gameType": self.game_type,
            "detail": {
                "installed": True,
                "path": str(self.directory(base)),
                "version": self.install["latest_version"],
                "shortcut": "",
                "keyBindSettingVer": "",
            },
        }
