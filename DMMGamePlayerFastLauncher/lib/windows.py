from __future__ import annotations

import ctypes
import logging
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tkinter import Wm
from xml.sax.saxutils import escape

from dmmgameplayer.game_install import ProgramRunner
from dmmgameplayer.runtime import Native, Runtime
from lib.operating_system import AdminRunError, OperatingSystem, ShortcutCreateError
from static.config import AssetsPathConfig, DataPathConfig, SchtasksConfig


@dataclass(frozen=True)
class WindowsProgramRunner(ProgramRunner):
    """Runs a program and waits for it. One that wants administrator rights is started elevated, which shows the UAC prompt."""

    system: Windows
    prefix: list[str]

    def run(self, path: Path, param: str, directory: Path, admin: bool) -> None:
        if admin:
            self.system.admin_run_wait([*self.prefix, str(path), param], cwd=directory)
        else:
            command = " ".join([*self.prefix, f'"{path}"', param])
            subprocess.Popen(command, cwd=directory, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).wait()


class Windows(OperatingSystem):
    """Windows. pywin32 is imported where it is used, so that the module can be imported elsewhere."""

    DESCRIPTION = "DMMGamePlayerFastLauncher"

    @property
    def uac(self) -> bool:
        return True

    @property
    def schtasks(self) -> Path:
        return Path(os.getenv("SYSTEMROOT", default="")).joinpath("System32", "schtasks.exe")

    def desktop(self) -> Path:
        from windows_pathlib import WindowsPathlib

        return WindowsPathlib.desktop()

    def games_folder(self) -> Path:
        return Path.home().joinpath("Games")

    def dgp_program_folder(self) -> Path:
        return Path(os.getenv("PROGRAMFILES", default="")).joinpath("DMMGamePlayer")

    def dgp_data_folder(self) -> Path:
        return Path(os.getenv("APPDATA", default="")).joinpath("dmmgameplayer5")

    @property
    def proton(self) -> bool:
        return False

    def runtime(self, launch_prefix: list[str], proton: Path | None) -> Runtime:
        return Native(launch_prefix)

    def launch_prefix(self) -> str:
        return ""

    def protect(self, data: bytes) -> bytes:
        """Encrypt with DPAPI. Only the Windows user who encrypted the data can decrypt it."""
        from win32 import win32crypt

        return win32crypt.CryptProtectData(data, self.DESCRIPTION)

    def unprotect(self, data: bytes) -> bytes:
        from win32 import win32crypt

        return win32crypt.CryptUnprotectData(data, None, None, None, 0)[1]

    def run(self, args: list[str], cwd: Path | None = None) -> subprocess.Popen:
        logging.info({"cwd": cwd, "args": args})
        return subprocess.Popen(args, cwd=cwd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def needs_elevation(self) -> bool:
        try:
            return not ctypes.windll.shell32.IsUserAnAdmin()
        except Exception:
            return True

    def admin_run(self, args: list[str], cwd: Path | None = None) -> None:
        """Start a process elevated. Windows shows the UAC prompt."""
        file, *args = args
        logging.info({"cwd": cwd, "args": args, "file": file})
        code = ctypes.windll.shell32.ShellExecuteW(None, "runas", str(file), " ".join([f"{arg}" for arg in args]), None if cwd is None else str(cwd), 1)
        # ShellExecuteW returns a value greater than 32 on success
        if code <= 32:
            raise AdminRunError(code)

    def program_runner(self, prefix: list[str]) -> ProgramRunner:
        return WindowsProgramRunner(self, prefix)

    def shortcut_path(self, name: str) -> Path:
        return self.desktop().joinpath(name).with_suffix(".lnk")

    def create_shortcut(self, name: str, command: list[str], icon: Path) -> None:
        self.create_shortcut_file(self.shortcut_path(name), command, icon)

    def create_shortcut_file(self, source: Path, command: list[str], icon: Path) -> None:
        """Create the .lnk file `source` with PowerShell."""
        target, *args = command
        template = AssetsPathConfig.SHORTCUT.read_text(encoding="utf-8")
        template = template.replace(r"{{SOURCE}}", str(source.absolute()))
        template = template.replace(r"{{TARGET}}", target)
        template = template.replace(r"{{WORKING_DIRECTORY}}", os.getcwd())
        template = template.replace(r"{{ICON_LOCATION}}", str(icon.absolute()))
        template = template.replace(r"{{ARGUMENTS}}", " ".join(f"{x}" for x in args))

        logging.info(template)
        script = template.replace('"', '\\"').replace("\n", "").replace("\r", "")
        if subprocess.call(f'powershell -Command "{script}"', shell=True) != 0 or not source.exists():
            raise ShortcutCreateError(source)

    def open_folder(self, path: Path) -> None:
        os.startfile(path)

    def set_window_icon(self, window: Wm) -> None:
        window.iconbitmap(default=str(AssetsPathConfig.ICON_MAIN))

    def user_sid(self) -> str:
        """The SID of the current user."""
        import win32security

        sid, domain, type = win32security.LookupAccountName("", os.getlogin())
        return win32security.ConvertSidToStringSid(sid)


class Schtasks:
    """A task of the Task Scheduler that starts a game shortcut elevated, without the UAC prompt."""

    file: str
    name: str

    def __init__(self, args: str) -> None:
        self.system = Windows()
        self.file = SchtasksConfig.FILE.format(os.getlogin(), args)
        self.name = SchtasksConfig.NAME.format(self.file)
        self.args = args

    @property
    def xml_path(self) -> Path:
        return DataPathConfig.SCHTASKS.joinpath(self.file).with_suffix(".xml")

    @property
    def command(self) -> list[str]:
        """What a shortcut runs to start the task."""
        return [str(self.system.schtasks), "/run", "/tn", self.name]

    def check(self) -> bool:
        return not self.xml_path.exists()

    def set(self) -> None:
        template = AssetsPathConfig.SCHTASKS.read_text(encoding="utf-8")
        command, *args = [*self.system.launcher_command(), self.args, "--type", "game"]

        template = template.replace(r"{{UID}}", escape(self.file))
        template = template.replace(r"{{SID}}", self.system.user_sid())
        template = template.replace(r"{{COMMAND}}", escape(command))
        template = template.replace(r"{{ARGUMENTS}}", escape(" ".join(f"{x}" for x in args)))
        template = template.replace(r"{{WORKING_DIRECTORY}}", escape(os.getcwd()))

        # schtasks reads the file as UTF-16 (as declared in the template) or the ANSI code page, never UTF-8
        self.xml_path.write_text(template, encoding="utf-16")
        # /f: replace a task left by an earlier, rolled back registration instead of asking in the elevated console
        create_args = [str(self.system.schtasks), "/create", "/f", "/xml", str(self.xml_path.absolute()), "/tn", self.name]

        try:
            self.system.admin_run(create_args)
        except AdminRunError:
            self.xml_path.unlink()
            raise

    def delete(self) -> None:
        self.system.admin_run([str(self.system.schtasks), "/delete", "/tn", self.name, "/f"])
