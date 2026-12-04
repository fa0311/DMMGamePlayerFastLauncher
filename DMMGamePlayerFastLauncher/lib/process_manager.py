import ctypes
import functools
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from xml.sax.saxutils import escape

import psutil
import win32security
from lib.game_install import ProgramRunner
from static.config import AssetsPathConfig, DataPathConfig, SchtasksConfig
from static.env import Env


class AdminRunError(OSError):
    """ShellExecuteW failed to start an elevated process. `code` is its return value (5 when the UAC prompt is declined)."""

    def __init__(self, code: int):
        self.code = code
        super().__init__(f"ShellExecuteW failed with code {code}")


class ProcessNotFoundError(LookupError):
    def __init__(self, name: str):
        self.name = name
        super().__init__(f"Process not found: {name}")


class ProcessIdManager:
    process: list[tuple[int, str | None]]

    def __init__(self, _process: list[tuple[int, str | None]] | None = None) -> None:
        if _process is None:
            # Fetch pid + exe in a single process_iter pass. attrs= populates `.info`
            # and yields None for exe when access is denied (same result as the old
            # per-process .exe() try/except), but avoids one syscall per process.
            self.process = [(p.info["pid"], p.info["exe"]) for p in psutil.process_iter(attrs=["pid", "exe"])]
        else:
            self.process = _process

    def __sub__(self, other: "ProcessIdManager") -> "ProcessIdManager":
        process = [x for x in self.process if x not in other.process]
        return ProcessIdManager(process)

    def __add__(self, other: "ProcessIdManager") -> "ProcessIdManager":
        process = list(set(self.process + other.process))
        return ProcessIdManager(process)

    def __repr__(self) -> str:
        return "\n".join([f"{x[0]}: {x[1]}" for x in self.process]) + "\n"

    def new_process(self) -> "ProcessIdManager":
        return ProcessIdManager() - self

    def search(self, name: str) -> int:
        process = [x[0] for x in self.process if x[1] == name]
        if len(process) == 0:
            raise ProcessNotFoundError(name)
        return process[0]

    def search_or_none(self, name: str) -> int | None:
        process = [x[0] for x in self.process if x[1] == name]
        if len(process) != 1:
            return None
        return process[0]


class ProcessManager:
    @staticmethod
    def admin_run(args: list[str], cwd: str | None = None) -> int:
        """Start a process elevated. Windows shows the UAC prompt, and nothing is known about the process afterwards."""
        file, *args = args
        logging.info({"cwd": cwd, "args": args, "file": file})
        code = ctypes.windll.shell32.ShellExecuteW(None, "runas", str(file), " ".join([f"{arg}" for arg in args]), cwd, 1)
        # ShellExecuteW returns a value greater than 32 on success
        if code <= 32:
            raise AdminRunError(code)
        return code

    @staticmethod
    def admin_run_wait(args: list[str], cwd: str | None = None) -> None:
        """Start a process elevated and wait until it exits."""
        pid_manager = ProcessIdManager()
        ProcessManager.admin_run(args, cwd=cwd)
        pid = pid_manager.new_process().search(args[0])
        while psutil.pid_exists(pid):
            time.sleep(1)

    @staticmethod
    def admin_check() -> bool:
        try:
            return ctypes.windll.shell32.IsUserAnAdmin()
        except Exception:
            return False

    @staticmethod
    def run(args: list[str] | str, cwd: str | None = None) -> subprocess.Popen:
        logging.info({"cwd": cwd, "args": args})
        return subprocess.Popen(args, cwd=cwd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    @staticmethod
    def run_ps(args: str) -> int:
        logging.info(args)
        args = args.replace('"', '\\"').replace("\n", "").replace("\r", "")
        text = f'powershell -Command "{args}"'
        return subprocess.call(text, shell=True)


class WindowsProgramRunner(ProgramRunner):
    def run(self, path: Path, param: str, directory: Path, admin: bool) -> None:
        if admin:
            ProcessManager.admin_run_wait([str(path), param], cwd=str(directory))
        else:
            ProcessManager.run(f'"{path}" {param}', cwd=str(directory)).wait()


@functools.lru_cache(maxsize=1)
def get_sid() -> str:
    # The current user's SID is constant for the process lifetime; cache the
    # win32 lookup so repeated Schtasks operations don't re-query it.
    username = os.getlogin()
    sid, domain, type = win32security.LookupAccountName("", username)
    sidstr = win32security.ConvertSidToStringSid(sid)
    return sidstr


class Schtasks:
    file: str
    name: str

    def __init__(self, args: str) -> None:
        self.file = SchtasksConfig.FILE.format(os.getlogin(), args)
        self.name = SchtasksConfig.NAME.format(self.file)
        self.args = args

    @property
    def xml_path(self) -> Path:
        return DataPathConfig.SCHTASKS.joinpath(self.file).with_suffix(".xml")

    def check(self) -> bool:
        return not self.xml_path.exists()

    def set(self) -> None:
        with open(AssetsPathConfig.SCHTASKS, encoding="utf-8") as f:
            template = f.read()

        if Env.DEVELOP:
            command = Path(sys.executable)
            args = [str(Path(sys.argv[0]).absolute()), self.args, "--type", "game"]
        else:
            command = Path(sys.argv[0])
            args = [self.args, "--type", "game"]

        template = template.replace(r"{{UID}}", escape(self.file))
        template = template.replace(r"{{SID}}", get_sid())
        template = template.replace(r"{{COMMAND}}", escape(str(command.absolute())))
        template = template.replace(r"{{ARGUMENTS}}", escape(" ".join(f"{x}" for x in args)))
        template = template.replace(r"{{WORKING_DIRECTORY}}", escape(os.getcwd()))

        # schtasks reads the file as UTF-16 (as declared in the template) or the ANSI code page, never UTF-8
        with open(self.xml_path, "w", encoding="utf-16") as f:
            f.write(template)
        # /f: replace a task left by an earlier, rolled back registration instead of asking in the elevated console
        create_args = [Env.SCHTASKS, "/create", "/f", "/xml", str(self.xml_path.absolute()), "/tn", self.name]

        try:
            ProcessManager.admin_run(create_args)
        except AdminRunError:
            self.xml_path.unlink()
            raise

    def delete(self) -> None:
        delete_args = [Env.SCHTASKS, "/delete", "/tn", self.name, "/f"]
        ProcessManager.admin_run(delete_args)


class ShortcutCreateError(OSError):
    def __init__(self, source: Path):
        self.source = source
        super().__init__(f"Failed to create the shortcut {source}")


class Shortcut:
    @staticmethod
    def create(source: Path, target: Path | None = None, args: list[str] | None = None, icon: Path | None = None) -> None:
        """Create the shortcut file `source`. Without `target`, it starts this launcher with `args`."""
        with open(AssetsPathConfig.SHORTCUT, encoding="utf-8") as f:
            template = f.read()
        if icon is None:
            icon = Path(sys.argv[0])
        if args is None:
            args = []

        if target is None:
            if Env.DEVELOP:
                target = Path(sys.executable)
                args.insert(0, str(Path(sys.argv[0]).absolute()))
            else:
                target = Path(sys.argv[0])

        template = template.replace(r"{{SOURCE}}", str(source.absolute()))
        template = template.replace(r"{{TARGET}}", str(target))
        template = template.replace(r"{{WORKING_DIRECTORY}}", os.getcwd())
        template = template.replace(r"{{ICON_LOCATION}}", str(icon.absolute()))
        template = template.replace(r"{{ARGUMENTS}}", " ".join(f"{x}" for x in args))

        if ProcessManager.run_ps(template) != 0 or not source.exists():
            raise ShortcutCreateError(source)
