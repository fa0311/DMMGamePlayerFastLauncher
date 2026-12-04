from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import yaml
from lib.dgp_session import DgpAgreementRequiredError, DgpSession, check_response
from lib.game_files import UpdateProgress
from lib.game_install import GameInstall, ProgramRunner
from lib.game_store import GameAgreement
from lib.installed_games import InstalledGames


class AgreementDeclinedError(Exception):
    """The terms of use of a game of the manifest were not agreed to."""

    def __init__(self, product_id: str):
        self.product_id = product_id
        super().__init__(f"The terms of use of {product_id} were not agreed to")


class ManifestAction(Enum):
    ADDED = "added to My Games"
    AGREED = "agreed to the terms of use"
    INSTALLED = "installed"
    UPDATED = "updated"
    UP_TO_DATE = "up to date"


@dataclass(frozen=True)
class ManifestStep:
    """Something apply() has done to a game, or found already done."""

    product_id: str
    action: ManifestAction
    version: str


@dataclass(frozen=True)
class ManifestGame:
    """A game of the manifest. agree_to_terms declares that its terms of use have been read and are agreed to."""

    product_id: str
    game_type: str
    agree_to_terms: bool

    ADULT_GAME_TYPES = ("ACL", "AMAIN")

    @classmethod
    def from_dict(cls, game: dict) -> ManifestGame:
        return cls(game["product_id"], game.get("game_type", "GCL"), game.get("agree_to_terms", False))

    @property
    def adult(self) -> bool:
        return self.game_type in self.ADULT_GAME_TYPES


@dataclass(frozen=True)
class GameManifest:
    """The games that are to be installed and the folder they go to. apply() makes it true."""

    directory: Path
    games: list[ManifestGame]

    @classmethod
    def load(cls, path: Path) -> GameManifest:
        manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
        return cls(Path(manifest["directory"]).expanduser(), [ManifestGame.from_dict(x) for x in manifest["games"]])

    def apply(
        self,
        session: DgpSession,
        installed: InstalledGames,
        runner: ProgramRunner,
        agree: Callable[[ManifestGame, list[GameAgreement]], bool],
        progress: UpdateProgress,
    ) -> Iterator[ManifestStep]:
        """Add the games to My Games, install the ones that are not and update the others. Yields what it does.

        agree is asked about the terms of use of a game that does not declare agree_to_terms.
        """
        my_games = {x["product_id"] for x in check_response(session.my_games().json())["data"]}
        for game in self.games:
            if game.adult:
                session.verify_age()
            if game.product_id not in my_games:
                check_response(session.add_my_game(game.product_id, game.game_type).json())
                yield ManifestStep(game.product_id, ManifestAction.ADDED, "")
            try:
                install = GameInstall.fetch(session, game.product_id, game.game_type)
            except DgpAgreementRequiredError:
                if not (game.agree_to_terms or agree(game, GameAgreement.fetch(session, game.product_id))):
                    raise AgreementDeclinedError(game.product_id) from None
                GameAgreement.confirm(session, game.product_id, game.game_type)
                yield ManifestStep(game.product_id, ManifestAction.AGREED, "")
                install = GameInstall.fetch(session, game.product_id, game.game_type)
            yield ManifestStep(game.product_id, self.install(install, installed, runner, progress), install.version)

    def install(self, install: GameInstall, installed: InstalledGames, runner: ProgramRunner, progress: UpdateProgress) -> ManifestAction:
        """Install the game, or update the one that is installed."""
        if not installed.is_installed(install.product_id):
            install.download(self.directory, runner, progress)
            installed.add_game(install.content(self.directory))
            return ManifestAction.INSTALLED
        config = installed.config()
        game = InstalledGames.find_game(config, install.product_id)
        if game["detail"]["version"] == install.version:
            return ManifestAction.UP_TO_DATE
        install.files().update(Path(game["detail"]["path"]), progress=progress)
        game["detail"]["version"] = install.version
        installed.write_config(config)
        return ManifestAction.UPDATED
