from __future__ import annotations

import json
import os
import shlex
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from dmmgameplayer.dgp_session import Device, DgpLoginRequiredError, DgpSession, check_response
from dmmgameplayer.game_files import UpdateProgress
from dmmgameplayer.game_install import GameInstall, GameUninstall, ProgramRunner
from dmmgameplayer.game_store import GameAgreement, MyGame, StoreGame, StoreSearch
from dmmgameplayer.installed_games import DgpGameAlreadyInstalledError, InstalledGame, InstalledGames
from dmmgameplayer.login import Login
from dmmgameplayer.wine import DrmAuthToken


class TokenStore(ABC):
    """Where the access token of the account is kept between runs."""

    @abstractmethod
    def read(self) -> dict[str, str] | None:
        """The token that has been written, or None when there is none."""

    @abstractmethod
    def write(self, token: dict[str, str]) -> None:
        """Keep the token of a login."""


@dataclass(frozen=True)
class FileTokenStore(TokenStore):
    """Keeps the access token in a file only the user may read."""

    path: Path

    def read(self) -> dict[str, str] | None:
        if not self.path.exists():
            return None
        return json.loads(self.path.read_text(encoding="utf-8"))

    def write(self, token: dict[str, str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump(token, f)


@dataclass(frozen=True)
class LaunchInfo:
    """What it takes to start a game once: DMM hands out the arguments for one start at a time."""

    product_id: str
    program: Path
    # The arguments carry the token of one start. Neither token is shown when the object is printed or logged
    arguments: list[str] = field(repr=False)
    # The token a DRM protected game reads when it starts
    drm_auth_token: str | None = field(repr=False)

    @classmethod
    def from_response(cls, game: InstalledGame, launch: dict) -> LaunchInfo:
        """launch is the data of the launch API."""
        return cls(
            product_id=game.product_id,
            program=game.path.joinpath(launch["exec_file_name"]),
            arguments=shlex.split(launch["execute_args"]),
            drm_auth_token=launch.get("drm_auth_token"),
        )

    @property
    def directory(self) -> Path:
        """The folder the game is started in."""
        return self.program.parent

    def command(self, prefix: list[str]) -> list[str]:
        """The command that starts the game. prefix is what a Windows program is started through, such as wine."""
        return [*prefix, str(self.program), *self.arguments]

    def write_drm_auth_token(self, user_profile: Path) -> None:
        """Leave the token where the game looks for it: in %USERPROFILE% of the Windows the game runs on."""
        if self.drm_auth_token is not None:
            DrmAuthToken.write(user_profile, self.product_id, self.drm_auth_token)


@dataclass(frozen=True)
class DMMClient:
    """The games of a DMM account on this PC: the ones of the account, the ones that are installed,
    and how a game is installed, updated, launched and uninstalled. DMM GAMES PLAYER is not needed."""

    token_store: TokenStore
    # How the user logs in when the kept access token is no longer accepted
    user_login: Login
    device: Device
    installed: InstalledGames
    # Runs the programs a game brings to be installed with
    runner: ProgramRunner

    ADULT_GAME_TYPES = ("ACL", "AMAIN")

    @classmethod
    def at(cls, data_dir: Path, user_login: Login, runner: ProgramRunner) -> DMMClient:
        """A client that keeps everything in data_dir: the access token, the device and the list of installed games."""
        return cls(
            token_store=FileTokenStore(data_dir.joinpath("token.json")),
            user_login=user_login,
            device=Device.of_file(data_dir.joinpath("device.json")),
            installed=InstalledGames(data_dir.joinpath("dmmgame.cnf")),
            runner=runner,
        )

    def login(self) -> DgpSession:
        """Let the user log in, and keep the access token."""
        session = DgpSession(device=self.device.params)
        session.login_with(self.user_login)
        self.token_store.write(session.actauth)
        return session

    def session(self, adult: bool = False) -> DgpSession:
        """A logged in session. The user only has to log in once the kept access token is no longer accepted.

        adult answers the age check of DMM, which the adult games ask for.
        """
        session = self.kept_session() or self.login()
        if adult:
            session.verify_age()
        return session

    def kept_session(self) -> DgpSession | None:
        """A session with the kept access token, if DMM still accepts it."""
        token = self.token_store.read()
        if token is None:
            return None
        session = DgpSession(token, self.device.params)
        try:
            check_response(session.post_dgp(session.USER_INFO).json())
        except DgpLoginRequiredError:
            return None
        return session

    def game_session(self, game_type: str) -> DgpSession:
        return self.session(game_type in self.ADULT_GAME_TYPES)

    def search(self, keyword: str = "", adult: bool = False) -> list[StoreGame]:
        """The free games of the store whose title matches keyword: the adult ones, or the others."""
        return StoreSearch.all(self.session(adult), keyword, adult)

    def library(self) -> list[MyGame]:
        """The games of My Games of the account, without the ones played in a browser."""
        return MyGame.fetch(self.session())

    def add(self, product_id: str, game_type: str) -> None:
        """Add a free game to My Games."""
        check_response(self.game_session(game_type).add_my_game(product_id, game_type).json())

    def remove(self, product_id: str, game_type: str) -> None:
        """Take a game out of My Games."""
        check_response(self.game_session(game_type).remove_my_game(product_id, game_type).json())

    def installed_games(self) -> list[InstalledGame]:
        return [InstalledGame.from_content(x) for x in self.installed.games()]

    def installed_game(self, product_id: str) -> InstalledGame:
        return InstalledGame.from_content(self.installed.game(product_id))

    def agreements(self, product_id: str, game_type: str) -> list[GameAgreement]:
        """The terms of use of a game. install() raises DgpAgreementRequiredError until they have been agreed to."""
        return GameAgreement.fetch(self.game_session(game_type), product_id)

    def agree(self, product_id: str, game_type: str) -> None:
        """Agree to the terms of use of a game."""
        GameAgreement.confirm(self.game_session(game_type), product_id, game_type)

    def install(self, product_id: str, game_type: str, directory: Path, progress: UpdateProgress | None = None) -> InstalledGame:
        """Install a game of My Games. It gets a folder of its own in directory."""
        if self.installed.is_installed(product_id):
            raise DgpGameAlreadyInstalledError(product_id)
        game = GameInstall.fetch(self.game_session(game_type), product_id, game_type)
        game.download(directory, self.runner, progress)
        self.installed.add_game(game.content(directory))
        return self.installed_game(product_id)

    def update(self, product_id: str, progress: UpdateProgress | None = None) -> None:
        """Update an installed game to the latest version."""
        game = self.installed_game(product_id)
        latest = GameInstall.fetch(self.game_session(game.game_type), product_id, game.game_type)
        if game.version == latest.version:
            return
        latest.files().update(game.path, progress=progress)
        self.installed.set_version(product_id, latest.version)

    def uninstall(self, product_id: str) -> None:
        """Uninstall an installed game: with its own uninstaller, or by deleting its folder."""
        game = self.installed_game(product_id)
        GameUninstall.fetch(self.game_session(game.game_type), product_id, game.game_type).run(game.path, self.runner)
        self.installed.remove_game(product_id)

    def launch_info(self, product_id: str) -> LaunchInfo:
        """What it takes to start an installed game now. It is good for one start."""
        game = self.installed_game(product_id)
        launch = check_response(self.game_session(game.game_type).launch(product_id, game.game_type).json())
        return LaunchInfo.from_response(game, launch["data"])

    def request_device_code(self) -> None:
        """Have DMM send the code that authenticates this device to the e-mail address of the account.

        Needed once, when launch_info() raises DgpDeviceCheckError.
        """
        session = self.session()
        check_response(session.post_device_dgp(session.HARDWARE_CODE).json())

    def authenticate_device(self, name: str, code: str) -> None:
        """Authenticate this device with the code of request_device_code(). name is what the list of devices of the account calls it."""
        session = self.session()
        check_response(session.post_device_dgp(session.HARDWARE_CONF, json={"hardware_name": name, "auth_code": code}).json())
