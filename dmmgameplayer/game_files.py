from __future__ import annotations

import concurrent.futures
import hashlib
import os
import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from urllib.parse import parse_qsl

from dmmgameplayer.dgp_session import DgpSession


class UpdatePhase(Enum):
    CHECK = "check"
    DOWNLOAD = "download"


class UpdateProgress:
    """How far GameFiles.update() has got, in bytes. The threads of update() write it; whoever shows it reads it.

    listener is called with the phase, the bytes done and the bytes of the whole phase whenever they change.
    It is called on the threads of update(), several of them at once.
    """

    def __init__(self, listener: Callable[[UpdatePhase, int, int], object] | None = None):
        self.lock = threading.Lock()
        self.phase = UpdatePhase.CHECK
        self.done = 0
        self.total = 0
        self.listener = listener

    def start(self, phase: UpdatePhase, total: int) -> None:
        with self.lock:
            self.phase, self.done, self.total = phase, 0, total
        self.changed()

    def add(self, size: int) -> None:
        with self.lock:
            self.done += size
        self.changed()

    def read(self) -> tuple[UpdatePhase, int, int]:
        """The phase, the bytes done and the bytes of the whole phase, as of one moment."""
        with self.lock:
            return self.phase, self.done, self.total

    def changed(self) -> None:
        if self.listener is not None:
            self.listener(*self.read())


@dataclass(frozen=True)
class GameFile:
    """One file of a game, as the file list of DMM GAMES PLAYER describes it."""

    local_path: str
    url_path: str
    size: int
    hash: str
    timestamp: int
    check_hash: bool
    force_delete: bool

    CHUNK_SIZE = 1 << 20

    @classmethod
    def from_response(cls, file: dict) -> GameFile:
        return cls(
            local_path=file["local_path"],
            url_path=file["path"],
            size=file["size"],
            hash=file["hash"],
            timestamp=file["timestamp"],
            check_hash=file["check_hash_flg"],
            force_delete=file["force_delete_flg"],
        )

    def path(self, directory: Path) -> Path:
        return directory.joinpath(self.local_path[1:])

    def is_marked(self, directory: Path) -> bool:
        """Whether the file is still the one mark() has left: same size, same modification time."""
        try:
            stat = self.path(directory).stat()
        except OSError:
            return False
        return stat.st_size == self.size and stat.st_mtime_ns // 1_000_000 == self.timestamp

    def is_intact(self, directory: Path) -> bool:
        """Whether the content of the file is the one of the file list. Reads the whole file."""
        path = self.path(directory)
        try:
            if path.stat().st_size != self.size:
                return False
            digest = hashlib.md5()
            with open(path, "rb") as f:
                while chunk := f.read(self.CHUNK_SIZE):
                    digest.update(chunk)
        except OSError:
            return False
        return digest.hexdigest() == self.hash

    def mark(self, directory: Path) -> None:
        """Set the modification time to the one of the file list, so that is_marked() spares reading the file next time."""
        path = self.path(directory)
        os.utime(path, ns=(path.stat().st_atime_ns, self.timestamp * 1_000_000))


@dataclass(frozen=True)
class GameFiles:
    """The files of the latest version of a game, and where to download them from."""

    session: DgpSession
    domain: str
    signature: dict[str, str]
    files: list[GameFile]

    CHECK_WORKERS = 10

    @classmethod
    def fetch(cls, session: DgpSession, sign: str, file_list_url: str) -> GameFiles:
        """sign and file_list_url are the ones of the launch response."""
        data = session.get_dgp(session.API_DGP.format(file_list_url)).json()["data"]
        return cls(session, data["domain"], cls.signature_of(sign), [GameFile.from_response(x) for x in data["file_list"]])

    @staticmethod
    def signature_of(sign: str) -> dict[str, str]:
        """The query parameters that let a file be downloaded, out of the signed cookie an API response carries."""
        cookie = dict(parse_qsl(sign.replace(";", "&")))
        return {
            "Policy": cookie["CloudFront-Policy"],
            "Signature": cookie["CloudFront-Signature"],
            "Key-Pair-Id": cookie["CloudFront-Key-Pair-Id"],
        }

    def update(self, directory: Path, verify: bool = False, progress: UpdateProgress | None = None) -> list[GameFile]:
        """Download the files that differ from the file list. Returns them.

        A file update() has checked or downloaded before is not read again as long as its size and
        modification time are untouched. verify reads every file, which also finds a file that got corrupted.
        """
        progress = progress or UpdateProgress()
        outdated = self.outdated(directory, verify, progress)
        self.download(outdated, directory, progress)
        return outdated

    def outdated(self, directory: Path, verify: bool, progress: UpdateProgress) -> list[GameFile]:
        def is_outdated(file: GameFile) -> bool:
            if file.force_delete:
                file.path(directory).unlink(missing_ok=True)
                return False
            if not file.check_hash:
                # A file the game changes itself, such as its settings: it only has to be there
                return not file.path(directory).exists()
            if not verify and file.is_marked(directory):
                return False
            if not file.is_intact(directory):
                return True
            file.mark(directory)
            return False

        def check(file: GameFile) -> bool:
            outdated = is_outdated(file)
            progress.add(file.size)
            return outdated

        progress.start(UpdatePhase.CHECK, sum(x.size for x in self.files))
        return [file for file, outdated in self.each(check, self.files, self.CHECK_WORKERS) if outdated]

    def download(self, files: list[GameFile], directory: Path, progress: UpdateProgress) -> None:
        def save(file: GameFile) -> None:
            path = file.path(directory)
            path.parent.mkdir(parents=True, exist_ok=True)
            with self.session.get(f"{self.domain}/{file.url_path}", params=self.signature, stream=True) as res:
                res.raise_for_status()
                with open(path, "wb") as f:
                    for chunk in res.iter_content(GameFile.CHUNK_SIZE):
                        f.write(chunk)
                        progress.add(len(chunk))
            file.mark(directory)

        progress.start(UpdatePhase.DOWNLOAD, sum(x.size for x in files))
        for _ in self.each(save, self.download_order(files), self.session.MAX_CONNECTIONS):
            pass

    @staticmethod
    def download_order(files: list[GameFile]) -> list[GameFile]:
        """The largest file first, and the small ones spread between the large ones.

        The bytes and the number of the files advance together, which keeps the speed even: with the
        large files first and the small ones last, the speed drops at the end and the time left grows.
        """
        largest_first = deque(sorted(files, key=lambda x: x.size, reverse=True))
        total = sum(x.size for x in files)
        order: list[GameFile] = []
        size = 0
        while largest_first:
            behind = size * len(files) <= len(order) * total
            file = largest_first.popleft() if behind else largest_first.pop()
            order.append(file)
            size += file.size
        return order

    @staticmethod
    def each(task: Callable, files: list[GameFile], workers: int):
        """Run task for every file in parallel, yielding (file, result) as they finish."""
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            tasks = {pool.submit(task, x): x for x in files}
            for future in concurrent.futures.as_completed(tasks):
                yield tasks[future], future.result()
