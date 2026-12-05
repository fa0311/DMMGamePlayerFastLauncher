import dataclasses
import subprocess
import tkinter
import unittest
from pathlib import Path
from unittest import mock

from lib.game_run import GameRun
from models.shortcut_data import ShortcutData


class FakeProcess:
    pid = 100
    stdout = [b"line\n"]

    def wait(self, timeout: float):
        raise subprocess.TimeoutExpired("game", timeout)


class TestGameRun(unittest.TestCase):
    def setUp(self):
        root = tkinter.Tk()
        self.addCleanup(root.destroy)
        self.data = ShortcutData()
        self.data.product_id.set("game")
        self.directory = Path("games").joinpath("game")
        self.manager = mock.Mock()
        self.game = GameRun(system=self.manager, data=self.data, title="Title", directory=self.directory, exec_path=Path("game.exe"), args=["/token=a"], prefix=[])

        self.manager.run.return_value = FakeProcess()
        self.processes = self.patch("lib.game_run.ProcessIdManager").return_value.new_process.return_value
        self.presence = self.patch("lib.game_run.start_rich_presence")
        self.kill_children = self.patch("lib.game_run.GameRun.kill_children")
        self.pid_exists = self.patch("lib.game_run.psutil.pid_exists", return_value=False)
        self.patch("lib.game_run.time.sleep")

    def patch(self, target: str, **kwargs):
        patcher = mock.patch(target, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def test_run(self):
        with mock.patch.object(GameRun, "RELAUNCH_SECONDS", 0):
            self.game.run()
        self.manager.run.assert_called_once_with(["game.exe", "/token=a"], cwd=self.directory)
        self.presence.assert_called_once_with(100, "game", "Title", True)
        self.kill_children.assert_called_once_with(None)

    def test_run_with_prefix(self):
        game = dataclasses.replace(self.game, prefix=["gamemoderun", "wine"])
        with mock.patch.object(GameRun, "RELAUNCH_SECONDS", 0):
            game.run()
        self.manager.run.assert_called_once_with(["gamemoderun", "wine", "game.exe", "/token=a"], cwd=self.directory)

    def test_run_without_rich_presence(self):
        self.data.rich_presence.set(False)
        with mock.patch.object(GameRun, "RELAUNCH_SECONDS", 0):
            self.game.run()
        self.presence.assert_not_called()

    def test_run_with_external_tool(self):
        self.data.external_tool_path.set("tool.exe")
        with mock.patch.object(GameRun, "RELAUNCH_SECONDS", 0):
            self.game.run()
        self.assertEqual(self.manager.run.call_args_list[1], mock.call(["tool.exe"], cwd=self.directory))
        self.kill_children.assert_called_once_with(100)

    def test_run_follows_a_relaunched_game(self):
        self.processes.search_or_none.return_value = 200
        self.game.run()
        self.processes.search_or_none.assert_called_once_with(self.game.exe)
        self.assertEqual([call.args[0] for call in self.presence.call_args_list], [100, 200])
        self.pid_exists.assert_called_once_with(200)

    def test_run_without_a_relaunched_game(self):
        self.processes.search_or_none.return_value = None
        self.game.run()
        self.presence.assert_called_once()
        self.pid_exists.assert_not_called()

    def test_run_elevated(self):
        self.processes.search.return_value = 300
        with mock.patch.object(GameRun, "RELAUNCH_SECONDS", 0):
            self.game.run_elevated()
        self.manager.admin_run.assert_called_once_with(["game.exe", "/token=a"], cwd=self.directory)
        self.processes.search.assert_called_once_with(self.game.exe)
        self.presence.assert_called_once_with(300, "game", "Title", True)
        self.pid_exists.assert_called_once_with(300)

    def test_run_elevated_with_external_tool(self):
        self.data.external_tool_path.set("tool.exe")
        self.processes.search.return_value = 300
        self.processes.search_or_none.return_value = 400
        with mock.patch.object(GameRun, "RELAUNCH_SECONDS", 0):
            self.game.run_elevated()
        self.assertEqual(self.manager.admin_run.call_args_list[1], mock.call(["tool.exe"], cwd=self.directory))
        self.kill_children.assert_called_once_with(400)

    def test_run_and_kill(self):
        self.game.run_and_kill()
        self.kill_children.assert_called_once_with(100)
        self.presence.assert_not_called()


class TestDecode(unittest.TestCase):
    def test_utf8(self):
        self.assertEqual(GameRun.decode("ゲーム\r\n".encode()), "ゲーム")

    def test_cp932(self):
        self.assertEqual(GameRun.decode("ゲーム\r\n".encode("cp932")), "ゲーム")


if __name__ == "__main__":
    unittest.main()
