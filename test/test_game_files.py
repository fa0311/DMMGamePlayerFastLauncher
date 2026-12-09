import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.joinpath("DMMGamePlayerFastLauncher")))

from dmmgameplayer.game_files import GameFile, GameFiles, UpdatePhase, UpdateProgress

TIMESTAMP = 1700000000000


class FakeResponse:
    def __init__(self, content: bytes, status: int = 200):
        self.content = content
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def raise_for_status(self):
        if self.status != 200:
            raise RuntimeError(self.status)

    def iter_content(self, size: int):
        yield from (self.content[i : i + size] for i in range(0, len(self.content), size))


class FakeSession:
    """Serves the latest content of the files and remembers what has been asked for."""

    MAX_CONNECTIONS = 4

    def __init__(self, contents: dict[str, bytes]):
        self.contents = contents
        self.requested: list[str] = []

    def get(self, url: str, params=None, **kwargs):
        self.requested.append(url)
        if url not in self.contents:
            return FakeResponse(b"AccessDenied", 403)
        return FakeResponse(self.contents[url])


class GameFilesCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.latest = {"/a.bin": b"alpha", "/data/b.bin": b"bravo" * 1000, "/empty": b""}
        self.session = FakeSession({f"https://cdn/product{path}": content for path, content in self.latest.items()})
        self.files = self.game_files(self.latest)

    def game_files(self, contents: dict[str, bytes], **flags) -> GameFiles:
        files = [
            GameFile.from_response(
                {
                    "local_path": path,
                    "path": f"product{path}",
                    "size": len(content),
                    "hash": hashlib.md5(content).hexdigest(),
                    "timestamp": TIMESTAMP,
                    "check_hash_flg": True,
                    "force_delete_flg": False,
                    "protected_flg": False,
                }
                | flags
            )
            for path, content in contents.items()
        ]
        return GameFiles(self.session, "https://cdn", {}, files)  # type: ignore

    def write(self, path: str, content: bytes) -> Path:
        file = self.directory.joinpath(path[1:])
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
        return file

    def updated(self, **kwargs) -> list[str]:
        return sorted(x.local_path for x in self.files.update(self.directory, **kwargs))


class TestUpdate(GameFilesCase):
    def test_downloads_everything_into_an_empty_directory(self):
        self.assertEqual(self.updated(), sorted(self.latest))
        for path, content in self.latest.items():
            self.assertEqual(self.directory.joinpath(path[1:]).read_bytes(), content)

    def test_downloads_nothing_the_second_time(self):
        self.updated()
        self.session.requested.clear()
        self.assertEqual(self.updated(), [])
        self.assertEqual(self.session.requested, [])

    def test_downloads_only_the_file_that_differs(self):
        self.updated()
        self.write("/a.bin", b"old")
        self.assertEqual(self.updated(), ["/a.bin"])
        self.assertEqual(self.directory.joinpath("a.bin").read_bytes(), b"alpha")

    def test_keeps_a_file_that_is_already_the_latest(self):
        """A game installed by DMM GAMES PLAYER: the content is right, the modification time is not ours."""
        for path, content in self.latest.items():
            self.write(path, content)
        self.assertEqual(self.updated(), [])
        self.assertEqual(self.session.requested, [])

    def test_reports_the_bytes_of_the_download(self):
        progress = UpdateProgress()
        self.files.update(self.directory, progress=progress)
        size = sum(len(x) for x in self.latest.values())
        self.assertEqual(progress.read(), (UpdatePhase.DOWNLOAD, size, size))

    def test_reports_nothing_to_download_when_the_files_are_the_latest(self):
        self.updated()
        progress = UpdateProgress()
        self.files.update(self.directory, progress=progress)
        self.assertEqual(progress.read(), (UpdatePhase.DOWNLOAD, 0, 0))

    def test_reports_the_bytes_of_the_check(self):
        progress = UpdateProgress()
        self.files.outdated(self.directory, False, progress)
        size = sum(len(x) for x in self.latest.values())
        self.assertEqual(progress.read(), (UpdatePhase.CHECK, size, size))

    def test_fails_when_the_download_is_refused(self):
        self.session.contents.clear()
        with self.assertRaises(RuntimeError):
            self.updated()
        self.assertFalse(self.directory.joinpath("a.bin").exists())

    def test_deletes_a_file_marked_for_deletion(self):
        self.files = self.game_files({"/gone.bin": b"x"}, force_delete_flg=True)
        file = self.write("/gone.bin", b"x")
        self.assertEqual(self.updated(), [])
        self.assertFalse(file.exists())

    def test_leaves_a_file_that_is_not_to_be_checked(self):
        self.files = self.game_files({"/save.dat": b"default"}, check_hash_flg=False)
        file = self.write("/save.dat", b"played")
        self.assertEqual(self.updated(), [])
        self.assertEqual(file.read_bytes(), b"played")

    def test_downloads_a_missing_file_that_is_not_to_be_checked(self):
        self.files = self.game_files({"/a.bin": b"alpha"}, check_hash_flg=False)
        self.assertEqual(self.updated(), ["/a.bin"])
        self.assertEqual(self.directory.joinpath("a.bin").read_bytes(), b"alpha")

    def test_deletes_a_file_marked_for_deletion_that_is_not_to_be_checked(self):
        self.files = self.game_files({"/gone.bin": b"x"}, force_delete_flg=True, check_hash_flg=False)
        file = self.write("/gone.bin", b"x")
        self.assertEqual(self.updated(), [])
        self.assertFalse(file.exists())


class TestDownloadOrder(unittest.TestCase):
    def files(self, *sizes: int) -> list[GameFile]:
        return [GameFile(f"/{i}", f"product/{i}", size, "", TIMESTAMP, True, False) for i, size in enumerate(sizes)]

    def sizes(self, *sizes: int) -> list[int]:
        return [x.size for x in GameFiles.download_order(self.files(*sizes))]

    def test_starts_with_the_largest_file(self):
        self.assertEqual(self.sizes(1, 500, 30)[0], 500)

    def test_keeps_every_file(self):
        self.assertEqual(sorted(self.sizes(3, 1, 2, 2, 0)), [0, 1, 2, 2, 3])

    def test_spreads_the_small_files_between_the_large_ones(self):
        order = self.sizes(*[1000] * 4, *[1] * 96)
        self.assertEqual([i for i, size in enumerate(order) if size == 1000], [0, 25, 50, 75])

    def test_nothing_to_download(self):
        self.assertEqual(self.sizes(), [])


class TestMark(GameFilesCase):
    """Whether a file is read again is decided by its size and modification time."""

    def setUp(self):
        super().setUp()
        self.updated()
        self.file = self.directory.joinpath("a.bin")
        self.game_file = next(x for x in self.files.files if x.local_path == "/a.bin")

    def corrupt(self):
        """Change the content without touching the size or the modification time."""
        stat = self.file.stat()
        self.file.write_bytes(b"ALPHA")
        os.utime(self.file, ns=(stat.st_atime_ns, stat.st_mtime_ns))

    def test_a_downloaded_file_is_marked(self):
        self.assertTrue(self.game_file.is_marked(self.directory))

    def test_a_checked_file_is_marked(self):
        self.write("/a.bin", b"alpha")
        self.assertFalse(self.game_file.is_marked(self.directory))
        self.updated()
        self.assertTrue(self.game_file.is_marked(self.directory))

    def test_a_modified_file_is_read_again(self):
        self.write("/a.bin", b"ALPHA")
        self.assertEqual(self.updated(), ["/a.bin"])

    def test_a_new_version_of_the_same_size_is_downloaded(self):
        self.files = self.game_files({"/a.bin": b"omega"}, timestamp=TIMESTAMP + 1000)
        self.session.contents["https://cdn/product/a.bin"] = b"omega"
        self.assertEqual(self.updated(), ["/a.bin"])

    def test_update_does_not_notice_a_corrupted_file(self):
        self.corrupt()
        self.assertEqual(self.updated(), [])

    def test_verify_repairs_a_corrupted_file(self):
        self.corrupt()
        self.assertEqual(self.updated(verify=True), ["/a.bin"])
        self.assertEqual(self.file.read_bytes(), b"alpha")


if __name__ == "__main__":
    unittest.main()
