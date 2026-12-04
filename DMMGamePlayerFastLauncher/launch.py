import logging
import sys
import traceback
from base64 import b64encode
from collections.abc import Callable
from pathlib import Path

import customtkinter as ctk
from component.component import CTkProgressWindow
from customtkinter import CTk
from lib.account import Account, AccountTokenEmptyError, FileAccount
from lib.dgp_player import DgpTokenNotFoundError, DMMAlreadyRunningException
from lib.dgp_session import DgpSession
from lib.error_message import error_message
from lib.game_files import GameFiles, UpdateProgress
from lib.game_run import GameRun
from lib.installed_games import InstalledGames
from lib.process_manager import ProcessManager
from lib.thread import threading_wrapper
from lib.toast import ErrorWindow
from models.setting_data import AppConfig
from models.shortcut_data import LauncherShortcutData, ShortcutData
from static.config import DataPathConfig
from static.env import Env
from tab.home import HomeTab


class GameLauncher(CTk):
    loder: Callable

    def __init__(self, loder):
        super().__init__()

        self.title("DMMGamePlayer Fast Launcher")
        self.geometry("900x600")
        self.withdraw()
        loder(self)

    def create(self):
        HomeTab(self).create().pack(expand=True, fill=ctk.BOTH)
        return self

    @threading_wrapper
    def thread(self, id: str, kill: bool = False, force_non_uac: bool = False):
        try:
            if force_non_uac and not ProcessManager.admin_check():
                ProcessManager.admin_run_wait([sys.executable, id, "--type", "kill-game"])
            self.launch(id, kill, force_non_uac)
            self.quit()
        except Exception as e:
            if Env.DEVELOP:
                self.iconify()
                raise
            else:
                self.iconify()
                ErrorWindow(self, error_message(e), traceback.format_exc(), quit=True).create()

    def launch(self, id: str, kill: bool = False, force_non_uac: bool = False):
        path = DataPathConfig.SHORTCUT.joinpath(id).with_suffix(".json")
        data = ShortcutData.from_path(path)

        dgp_player = AppConfig.DATA.dgp_player()
        dgp_config = dgp_player.games.config()
        game = InstalledGames.find_game(dgp_config, data.product_id.get())
        account = Account.from_name(data.account_path.get())
        session, response = account.launch_game(data.product_id.get(), game["gameType"])
        launch = response["data"]

        if launch.get("drm_auth_token") is not None:
            self.write_drm_auth_token(data.product_id.get(), launch["drm_auth_token"])

        directory = Path(game["detail"]["path"])
        if data.auto_update.get() and launch["latest_version"] != game["detail"]["version"]:
            self.update_game(session, launch, directory)
            game["detail"]["version"] = launch["latest_version"]
            dgp_player.games.write_config(dgp_config)

        run = GameRun(
            data=data,
            title=launch["title"],
            directory=directory,
            exec_path=directory.joinpath(launch["exec_file_name"]).relative_to(directory),
            args=launch["execute_args"].split() + data.game_args.get().split(),
        )
        if kill:
            run.run_and_kill()
        elif launch["is_administrator"] and not ProcessManager.admin_check() and not force_non_uac:
            run.run_elevated()
        else:
            run.run()

    @staticmethod
    def write_drm_auth_token(product_id: str, token: str) -> None:
        """Leave the token where the game expects DMM GAMES PLAYER to have put it."""
        path = Env.DMM_GAME_PLAYER_HIDDEN_FOLDER.joinpath(b64encode(product_id.encode("utf-8")).decode("utf-8"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(token)

    def update_game(self, session: DgpSession, launch: dict, directory: Path) -> None:
        """Download the files of the latest version, showing the progress."""
        progress = UpdateProgress()
        box = CTkProgressWindow(self, progress).create()
        GameFiles.fetch(session, launch["sign"], launch["file_list_url"]).update(directory, progress=progress)
        box.destroy()


class LanchLauncher(CTk):
    loder: Callable

    def __init__(self, loder):
        super().__init__()

        self.title("DMMGamePlayer Fast Launcher")
        self.geometry("900x600")
        self.withdraw()
        loder(self)

    def create(self):
        HomeTab(self).create().pack(expand=True, fill=ctk.BOTH)
        return self

    @threading_wrapper
    def thread(self, id: str):
        try:
            self.launch(id)
            self.quit()
        except Exception as e:
            if not Env.DEVELOP:
                self.iconify()
                ErrorWindow(self, error_message(e), traceback.format_exc(), quit=True).create()
            raise

    def launch(self, id: str):
        dgp_player = AppConfig.DATA.dgp_player()
        if dgp_player.is_running():
            raise DMMAlreadyRunningException()

        path = DataPathConfig.ACCOUNT_SHORTCUT.joinpath(id).with_suffix(".json")
        data = LauncherShortcutData.from_path(path)

        account = FileAccount(data.account_path.get())

        before_token = dgp_player.token()

        session = account.session()
        if session.get_access_token() is None:
            raise AccountTokenEmptyError(account.name)
        dgp_player.write_token(session.actauth)

        dmm_args = data.dgp_args.get().split()
        process = ProcessManager.run(["DMMGamePlayer.exe"] + dmm_args, cwd=str(dgp_player.program_path.absolute()))

        assert process.stdout is not None
        for line in process.stdout:
            logging.debug(GameRun.decode(line))

        session = DgpSession(dgp_player.token())
        if session.get_access_token() is None:
            raise DgpTokenNotFoundError()
        account.save(session)
        dgp_player.write_token(before_token)
