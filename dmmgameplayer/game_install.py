from __future__ import annotations

import shlex
import shutil
import subprocess
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from dmmgameplayer.dgp_session import DgpSession, check_response
from dmmgameplayer.game_files import GameFile, GameFiles, UpdateProgress


class ProgramRunner(ABC):
    """Runs the programs a game brings to be installed with. How depends on the OS."""

    @abstractmethod
    def run(self, path: Path, param: str, directory: Path, admin: bool) -> None:
        """Run the program in directory, elevated if admin, and wait until it exits."""


@dataclass(frozen=True)
class PrefixProgramRunner(ProgramRunner):
    """Runs a Windows program through a launch prefix, such as wine, and waits for it."""

    prefix: list[str]

    def run(self, path: Path, param: str, directory: Path, admin: bool) -> None:
        # Like DMM GAMES PLAYER, the exit status is not taken for a failure: the installer of a runtime
        # ends with an error when a newer version of the runtime is installed already
        subprocess.run([*self.prefix, str(path), *shlex.split(param)], cwd=directory)


@dataclass(frozen=True)
class ExternalModule:
    """A program a game needs on the PC, such as a runtime. DMM GAMES PLAYER downloads and runs it before the game is installed."""

    domain: str
    url_path: str
    signature: dict[str, str]
    dir_name: str
    exec_file_name: str

    @classmethod
    def from_response(cls, module: dict) -> ExternalModule:
        return cls(module["domain"], module["module_file_url"], GameFiles.signature_of(module["sign"]), module["dir_name"], module["exec_file_name"])

    def install(self, session: DgpSession, directory: Path, runner: ProgramRunner) -> None:
        """Download the module into directory and run it elevated."""
        path = directory.joinpath(self.dir_name, self.exec_file_name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with session.get(f"{self.domain}/{self.url_path.lstrip('/')}", params=self.signature, stream=True) as res:
            res.raise_for_status()
            with open(path, "wb") as f:
                for chunk in res.iter_content(GameFile.CHUNK_SIZE):
                    f.write(chunk)
        runner.run(path, "", path.parent, admin=True)


@dataclass(frozen=True)
class ExternalInstaller:
    """The installer of a game that brings its own. DMM GAMES PLAYER downloads it into the folder of the game and runs it."""

    file_list_url: str
    sign: str
    exec_file_name: str
    exec_file_param: str
    is_administrator: bool

    @classmethod
    def from_response(cls, installer: dict) -> ExternalInstaller:
        return cls(
            file_list_url=installer["installer_file_list_url"],
            sign=installer["sign"],
            exec_file_name=installer["exec_file_name"],
            exec_file_param=installer["exec_file_param"] or "",
            is_administrator=installer["is_administrator"],
        )

    def install(self, session: DgpSession, directory: Path, runner: ProgramRunner) -> None:
        """Download the files of the installer into directory and run it."""
        files = GameFiles.fetch(session, self.sign, self.file_list_url)
        files.download(files.files, directory, UpdateProgress())
        runner.run(directory.joinpath(self.exec_file_name), self.exec_file_param, directory, admin=self.is_administrator)


@dataclass(frozen=True)
class GameInstall:
    """A game of My Games that is to be installed, as the install API describes its latest version."""

    session: DgpSession
    product_id: str
    game_type: str
    install: dict

    @classmethod
    def fetch(cls, session: DgpSession, product_id: str, game_type: str) -> GameInstall:
        response = check_response(session.install(product_id, game_type).json())
        return cls(session, product_id, game_type, response["data"])

    @property
    def version(self) -> str:
        return self.install["latest_version"]

    def files(self) -> GameFiles:
        return GameFiles.fetch(self.session, self.install["sign"], self.install["file_list_url"])

    def directory(self, base: Path) -> Path:
        """The folder of the game inside base, named as DMM GAMES PLAYER names it. A base that is that folder already is used as it is."""
        if base.name == self.install["install_dir"] and base.is_dir():
            return base
        return base.joinpath(self.install["install_dir"])

    def download(self, base: Path, runner: ProgramRunner, progress: UpdateProgress | None = None) -> None:
        """Install the game into its folder inside base, in the order DMM GAMES PLAYER does: modules, installer, files."""
        if self.install["has_modules"]:
            for module in self.install["modules"]:
                ExternalModule.from_response(module).install(self.session, Path(tempfile.gettempdir()).joinpath("dmmgp"), runner)
        if self.install["has_installer"]:
            ExternalInstaller.from_response(self.install["installer"]).install(self.session, self.directory(base), runner)
        self.files().update(self.directory(base), progress=progress)

    def content(self, base: Path) -> dict:
        """The entry DMM GAMES PLAYER writes to dmmgame.cnf once it has installed the game."""
        return {
            "productId": self.product_id,
            "gameType": self.game_type,
            "detail": {
                "installed": True,
                "path": str(self.directory(base)),
                "version": self.version,
                "shortcut": "",
                "keyBindSettingVer": "",
            },
        }


@dataclass(frozen=True)
class GameUninstall:
    """How an installed game is removed, as the uninstall API describes it."""

    uninstall: dict

    @classmethod
    def fetch(cls, session: DgpSession, product_id: str, game_type: str) -> GameUninstall:
        return cls(check_response(session.uninstall(product_id, game_type).json())["data"])

    def run(self, directory: Path, runner: ProgramRunner) -> None:
        """Remove the game from its folder the way DMM GAMES PLAYER does: with the uninstaller of the game, or by deleting the folder."""
        if self.uninstall["is_exec_uninstall_file"]:
            runner.run(directory.joinpath(self.uninstall["uninstall_file_name"]), self.uninstall["uninstall_file_param"], directory, admin=True)
        elif directory.exists():
            shutil.rmtree(directory)
