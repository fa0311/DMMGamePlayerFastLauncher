from __future__ import annotations

import functools
import subprocess
import sys
import time
from abc import ABC, abstractmethod
from pathlib import Path
from tkinter import Wm

import psutil
from dmmgameplayer.game_install import ProgramRunner
from dmmgameplayer.runtime import Runtime
from lib.process_manager import ProcessIdManager


class AdminRunError(OSError):
    """An elevated process could not be started. `code` is what ShellExecuteW returned (5 when the UAC prompt is declined)."""

    def __init__(self, code: int):
        self.code = code
        super().__init__(f"ShellExecuteW failed with code {code}")


class ShortcutCreateError(OSError):
    def __init__(self, source: Path):
        self.source = source
        super().__init__(f"Failed to create the shortcut {source}")


class OperatingSystem(ABC):
    """What the launcher asks of the operating system it runs on. Everything that differs between Windows and Linux is here."""

    @staticmethod
    @functools.cache
    def current() -> OperatingSystem:
        if sys.platform == "win32":
            from lib.windows import Windows

            return Windows()
        from lib.linux import Linux

        return Linux()

    @property
    @abstractmethod
    def uac(self) -> bool:
        """Whether a program can ask for administrator rights, which the user grants in a prompt."""

    @abstractmethod
    def desktop(self) -> Path:
        """The folder the shortcuts are created in."""

    @abstractmethod
    def games_folder(self) -> Path:
        """Where the games are installed unless the user chooses another folder."""

    @abstractmethod
    def dgp_program_folder(self) -> Path:
        """Where DMM GAMES PLAYER is installed by default."""

    @abstractmethod
    def dgp_data_folder(self) -> Path:
        """Where the list of the installed games, dmmgame.cnf, is kept by default."""

    @property
    @abstractmethod
    def proton(self) -> bool:
        """Whether the games can be started with Proton instead of the launch prefix."""

    @abstractmethod
    def runtime(self, launch_prefix: list[str], proton: Path | None) -> Runtime:
        """What the games are started with. proton is the folder of Proton when the user has chosen it."""

    @abstractmethod
    def launch_prefix(self) -> str:
        """The default of the command a game is started through, such as wine. Empty where the games run as they are."""

    @abstractmethod
    def protect(self, data: bytes) -> bytes:
        """Make data that is about to be stored unreadable for other users."""

    @abstractmethod
    def unprotect(self, data: bytes) -> bytes:
        """Undo protect()."""

    @abstractmethod
    def run(self, args: list[str], cwd: Path | None = None) -> subprocess.Popen:
        """Start a process. Its output can be read from stdout."""

    @abstractmethod
    def needs_elevation(self) -> bool:
        """Whether a program that wants administrator rights has to be started with admin_run()."""

    @abstractmethod
    def admin_run(self, args: list[str], cwd: Path | None = None) -> None:
        """Start a process with administrator rights. Nothing is known about the process afterwards."""

    def admin_run_wait(self, args: list[str], cwd: Path | None = None) -> None:
        """Start a process with administrator rights and wait until it exits. The process is found by the path of its program."""
        processes = ProcessIdManager()
        self.admin_run(args, cwd=cwd)
        pid = processes.new_process().search(args[0])
        while psutil.pid_exists(pid):
            time.sleep(1)

    @abstractmethod
    def program_runner(self, prefix: list[str]) -> ProgramRunner:
        """Runs the programs a game brings along, such as its installer, through the launch prefix."""

    @abstractmethod
    def shortcut_path(self, name: str) -> Path:
        """The file of the desktop shortcut with this name."""

    @abstractmethod
    def create_shortcut(self, name: str, command: list[str], icon: Path) -> None:
        """Create the desktop shortcut that runs command. icon is the program whose icon it shows, where the system can show it."""

    @abstractmethod
    def open_folder(self, path: Path) -> None:
        """Show a folder in the file manager."""

    @abstractmethod
    def set_window_icon(self, window: Wm) -> None:
        """Give a window the icon of the launcher."""

    def launcher_command(self) -> list[str]:
        """The command that starts this launcher: the built executable, or Python with the script when run from source."""
        if getattr(sys, "frozen", False):
            return [sys.executable]
        return [sys.executable, str(Path(sys.argv[0]).absolute())]
