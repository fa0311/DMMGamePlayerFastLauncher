from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

LOGGER = logging.getLogger("InstalledGames")


class DgpGameNotInstalledError(LookupError):
    def __init__(self, product_id: str):
        self.product_id = product_id
        super().__init__(f"{product_id} is not installed")


class DgpGameFolderNotFoundError(FileNotFoundError):
    """A game is listed as installed, but its folder is gone."""

    def __init__(self, product_id: str, path: Path):
        self.product_id = product_id
        self.path = path
        super().__init__(f"The folder of {product_id} does not exist: {path}")


class DgpGameAlreadyInstalledError(Exception):
    def __init__(self, product_id: str):
        self.product_id = product_id
        super().__init__(f"{product_id} is already installed")


@dataclass(frozen=True)
class InstalledGame:
    """A game that is installed on this PC."""

    product_id: str
    game_type: str
    path: Path
    version: str

    @classmethod
    def from_content(cls, game: dict) -> InstalledGame:
        """game is an entry of dmmgame.cnf."""
        return cls(game["productId"], game["gameType"], Path(game["detail"]["path"]), game["detail"]["version"])


@dataclass(frozen=True)
class InstalledGames:
    """dmmgame.cnf, the file DMM GAMES PLAYER lists the installed games in."""

    path: Path

    def config(self) -> dict:
        """The content of the file. The file does not exist until a game is installed."""
        if not self.path.exists():
            return {"contents": []}
        config = json.loads(self.path.read_text(encoding="utf-8"))
        LOGGER.info("READ dmmgame.cnf %s", config)
        return config

    def write_config(self, config: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(config, indent=4), encoding="utf-8")

    def games(self) -> list[dict]:
        """The entries of the installed games."""
        return [game for game in self.config()["contents"] if game["detail"]["installed"]]

    def game(self, product_id: str) -> dict:
        """The entry of an installed game."""
        return self.find_game(self.config(), product_id)

    def is_installed(self, product_id: str) -> bool:
        return any(game["productId"] == product_id for game in self.games())

    def add_game(self, game: dict) -> None:
        """Add the entry of a game that has been installed, in place of the one DMM GAMES PLAYER keeps of a game it has uninstalled."""
        config = self.config()
        if self.is_installed(game["productId"]):
            raise DgpGameAlreadyInstalledError(game["productId"])
        config["contents"] = [x for x in config["contents"] if x["productId"] != game["productId"]] + [game]
        # DMM GAMES PLAYER offers the folder of the last install for the next one
        config["defaultInstallDir"] = str(Path(game["detail"]["path"]).parent)
        self.write_config(config)

    def remove_game(self, product_id: str) -> None:
        """Remove the entry of a game that has been uninstalled."""
        config = self.config()
        config["contents"].remove(self.find_game(config, product_id))
        self.write_config(config)

    def set_version(self, product_id: str, version: str) -> None:
        """Record the version an installed game has been updated to."""
        config = self.config()
        self.find_game(config, product_id)["detail"]["version"] = version
        self.write_config(config)

    @staticmethod
    def find_game(config: dict, product_id: str) -> dict:
        for game in config["contents"]:
            if game["productId"] == product_id and game["detail"]["installed"]:
                return game
        raise DgpGameNotInstalledError(product_id)
