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


class DgpGameAlreadyInstalledError(Exception):
    def __init__(self, product_id: str):
        self.product_id = product_id
        super().__init__(f"{product_id} is already installed")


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

    def is_installed(self, product_id: str) -> bool:
        return any(game["productId"] == product_id for game in self.config()["contents"])

    def add_game(self, game: dict) -> None:
        """Add the entry of a game that has been installed."""
        config = self.config()
        if self.is_installed(game["productId"]):
            raise DgpGameAlreadyInstalledError(game["productId"])
        config["contents"].append(game)
        self.write_config(config)

    @staticmethod
    def find_game(config: dict, product_id: str) -> dict:
        """The entry of an installed game in the content of the file."""
        for game in config["contents"]:
            if game["productId"] == product_id:
                return game
        raise DgpGameNotInstalledError(product_id)
