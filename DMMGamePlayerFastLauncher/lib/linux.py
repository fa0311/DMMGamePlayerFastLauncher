from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path
from tkinter import PhotoImage, Wm

from dmmgameplayer.game_install import PrefixProgramRunner, ProgramRunner
from dmmgameplayer.runtime import Runtime
from dmmgameplayer.wine import Proton, Wine, WinePrefix
from lib.operating_system import OperatingSystem
from static.config import AssetsPathConfig


class Linux(OperatingSystem):
    """A Linux desktop. The games are Windows programs and run through Wine or Proton."""

    @property
    def uac(self) -> bool:
        return False

    def desktop(self) -> Path:
        if shutil.which("xdg-user-dir") is None:
            return Path.home().joinpath("Desktop")
        return Path(subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, check=True).stdout.strip())

    def games_folder(self) -> Path:
        # cli.py installs here as well, and it is the volume of the games in the Docker image
        return Path.home().joinpath("games")

    def dgp_program_folder(self) -> Path:
        return WinePrefix.of_wine().program_files().joinpath("DMMGamePlayer")

    def dgp_data_folder(self) -> Path:
        # cli.py keeps its dmmgame.cnf here as well
        return Path.home().joinpath(".dmmgameplayerfastlauncher")

    @property
    def proton(self) -> bool:
        return True

    def runtime(self, launch_prefix: list[str], proton: Path | None) -> Runtime:
        if proton is None:
            return Wine(launch_prefix)
        return Proton(proton)

    def launch_prefix(self) -> str:
        return "wine"

    def protect(self, data: bytes) -> bytes:
        # Linux has no counterpart of DPAPI; the permissions of the file keep other users out
        return data

    def unprotect(self, data: bytes) -> bytes:
        return data

    def run(self, args: list[str], cwd: Path | None = None) -> subprocess.Popen:
        # Wine writes a lot to stderr; reading it along with stdout keeps the pipe from filling up
        return subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def needs_elevation(self) -> bool:
        return False

    def admin_run(self, args: list[str], cwd: Path | None = None) -> None:
        self.run(args, cwd)

    def program_runner(self, prefix: list[str]) -> ProgramRunner:
        # Wine has no elevation, so a program that wants administrator rights runs like any other
        return PrefixProgramRunner(prefix)

    def shortcut_path(self, name: str) -> Path:
        return self.desktop().joinpath(f"{name}.desktop")

    def create_shortcut(self, name: str, command: list[str], icon: Path) -> None:
        """Write a desktop entry. The icon of a Windows program cannot be shown, so it gets the one of the launcher."""
        entry = [
            "[Desktop Entry]",
            "Type=Application",
            f"Name={name}",
            f"Exec={shlex.join(command)}",
            f"Path={os.getcwd()}",
            f"Icon={AssetsPathConfig.ICON_MAIN_PNG.absolute()}",
            "Terminal=false",
            "Comment=Made by DMMGamePlayerFastLauncher",
        ]
        path = self.shortcut_path(name)
        path.write_text("\n".join(entry) + "\n", encoding="utf-8")
        # Desktops only start a desktop entry that is executable
        path.chmod(0o755)

    def open_folder(self, path: Path) -> None:
        subprocess.Popen(["xdg-open", str(path)])

    def set_window_icon(self, window: Wm) -> None:
        window.iconphoto(True, PhotoImage(file=str(AssetsPathConfig.ICON_MAIN_PNG)))
