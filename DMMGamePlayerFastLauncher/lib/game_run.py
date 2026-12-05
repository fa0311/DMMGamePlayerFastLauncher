import logging
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import psutil
from lib.discord import start_rich_presence
from lib.operating_system import OperatingSystem
from lib.process_manager import ProcessIdManager
from models.shortcut_data import ShortcutData


@dataclass(frozen=True)
class GameRun:
    """One run of a game: starting its process and waiting until the game has exited."""

    system: OperatingSystem
    data: ShortcutData
    title: str
    directory: Path
    # Relative to `directory`
    exec_path: Path
    args: list[str]
    # What the game is started through, such as wine
    prefix: list[str]

    # A game that exits sooner than this is taken to have started another process of itself
    RELAUNCH_SECONDS = 10

    @property
    def command(self) -> list[str]:
        return [*self.prefix, str(self.exec_path), *self.args]

    @property
    def exe(self) -> str:
        """The path psutil reports for the process of the game."""
        return str(self.directory.joinpath(self.exec_path))

    def run(self) -> None:
        processes = ProcessIdManager()
        started = time.time()

        process = self.system.run(self.command, cwd=self.directory)
        tool_pid = None
        if self.data.external_tool_path.get() != "":
            tool_pid = self.system.run([self.data.external_tool_path.get()], cwd=self.directory).pid
        self.start_rich_presence(process.pid)

        assert process.stdout is not None
        for line in process.stdout:
            logging.debug(self.decode(line))

        self.wait_for_relaunch(processes, started)
        self.kill_children(tool_pid)

    def run_elevated(self) -> None:
        """Start the game as an administrator. The user is asked (UAC), and the process is found by its path."""
        processes = ProcessIdManager()
        started = time.time()

        self.system.admin_run(self.command, cwd=self.directory)
        pid = processes.new_process().search(self.exe)
        tool_pid = None
        if self.data.external_tool_path.get() != "":
            tool_processes = ProcessIdManager()
            self.system.admin_run([self.data.external_tool_path.get()], cwd=self.directory)
            tool_pid = tool_processes.new_process().search_or_none(self.data.external_tool_path.get())
        self.start_rich_presence(pid)

        self.wait_for_exit(pid)

        self.wait_for_relaunch(processes, started)
        self.kill_children(tool_pid)

    def run_and_kill(self) -> None:
        """Start the game and stop it right away."""
        process = self.system.run(self.command, cwd=self.directory)
        try:
            process.wait(2)
        except subprocess.TimeoutExpired:
            self.kill_children(process.pid)

    def wait_for_relaunch(self, processes: ProcessIdManager, started: float) -> None:
        """Some games exit right away and continue in a new process. Wait for that one as well.

        `processes` are the processes that existed before the game was started.
        """
        elapsed = time.time() - started
        if elapsed >= self.RELAUNCH_SECONDS:
            return
        logging.warning("Unexpected process termination")
        time.sleep(self.RELAUNCH_SECONDS - elapsed)
        logging.warning("Restarting the process")
        pid = processes.new_process().search_or_none(self.exe)
        if pid is not None:
            self.start_rich_presence(pid)
            self.wait_for_exit(pid)

    def start_rich_presence(self, pid: int) -> None:
        if self.data.rich_presence.get():
            start_rich_presence(pid, self.data.product_id.get(), self.title, self.data.rich_presence_image.get())

    @staticmethod
    def wait_for_exit(pid: int) -> None:
        while psutil.pid_exists(pid):
            time.sleep(1)

    @staticmethod
    def kill_children(pid: int | None) -> None:
        if pid is not None:
            for child in psutil.Process(pid).children(recursive=True):
                child.kill()

    @staticmethod
    def decode(line: bytes) -> str:
        for encoding in ("utf-8", "cp932"):
            try:
                return line.decode(encoding).strip()
            except UnicodeDecodeError:
                pass
        return str(line)
