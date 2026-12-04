from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from tkinter import Misc, StringVar

import customtkinter as ctk
import i18n
from component.component import ButtonComponent, CTkProgressWindow, OptionMenuComponent, OptionMenuTupleComponent, PaddingComponent
from customtkinter import CTkBaseClass, CTkLabel, CTkScrollableFrame
from lib.account import Account
from lib.dgp_player import DgpPlayer
from lib.dgp_session import DgpSession
from lib.game_files import GameFile, GameFiles, UpdateProgress
from lib.thread import threading_wrapper
from lib.toast import InputError, ToastController, error_toast
from models.setting_data import AppConfig
from static.config import DataPathConfig
from static.constant import Constant


@dataclass(frozen=True)
class InstalledGame:
    """A game DMM GAMES PLAYER has installed, along with what the launch API says about its latest version."""

    dgp_player: DgpPlayer
    dgp_config: dict
    game: dict
    session: DgpSession
    launch: dict

    @classmethod
    def fetch(cls, product_id: str, account_name: str) -> InstalledGame:
        if product_id == "":
            raise InputError(i18n.t("app.shortcut.product_id_not_entered"))
        dgp_player = AppConfig.DATA.dgp_player()
        dgp_config = dgp_player.config()
        game = DgpPlayer.find_game(dgp_config, product_id)
        session, response = Account.from_name(account_name).launch_game(product_id, game["gameType"])
        return cls(dgp_player, dgp_config, game, session, response["data"])

    def is_latest(self) -> bool:
        return self.game["detail"]["version"] == self.launch["latest_version"]

    def update(self, master: Misc, verify: bool) -> list[GameFile]:
        """Download the files that differ from the latest version, showing the progress. Returns them."""
        progress = UpdateProgress()
        box = CTkProgressWindow(master, progress).create()
        try:
            files = GameFiles.fetch(self.session, self.launch["sign"], self.launch["file_list_url"])
            downloaded = files.update(Path(self.game["detail"]["path"]), verify=verify, progress=progress)
        finally:
            box.destroy()
        self.game["detail"]["version"] = self.launch["latest_version"]
        self.dgp_player.write_config(self.dgp_config)
        return downloaded


class GameTab(CTkScrollableFrame):
    """Updates or verifies an installed game without launching it."""

    toast: ToastController
    product_id: StringVar
    account_path: StringVar

    def __init__(self, master: CTkBaseClass):
        super().__init__(master, fg_color="transparent")
        self.toast = ToastController(self)
        self.product_id = StringVar()
        self.account_path = StringVar(value=Constant.ALWAYS_EXTRACT_FROM_DMM)

    def create(self):
        product_ids = [x["productId"] for x in AppConfig.DATA.dgp_player().config()["contents"]]
        accounts = [(x.stem, x.stem) for x in DataPathConfig.ACCOUNT.iterdir() if x.suffix == ".bytes"]
        accounts.insert(0, (Constant.ALWAYS_EXTRACT_FROM_DMM, i18n.t("app.shortcut.always_extract_from_dmm")))

        CTkLabel(self, text=i18n.t("app.game.detail"), justify=ctk.LEFT).pack(anchor=ctk.W)
        text = i18n.t("app.shortcut.product_id")
        OptionMenuComponent(self, text=text, tooltip=i18n.t("app.shortcut.product_id_tooltip"), values=product_ids, variable=self.product_id).create()
        text = i18n.t("app.shortcut.account_path")
        OptionMenuTupleComponent(self, text=text, tooltip=i18n.t("app.game.account_path_tooltip"), values=accounts, variable=self.account_path).create()

        PaddingComponent(self, height=5).create()
        ButtonComponent(self, text=i18n.t("app.game.update"), tooltip=i18n.t("app.game.update_tooltip"), command=self.update_callback).create()
        ButtonComponent(self, text=i18n.t("app.game.verify_files"), tooltip=i18n.t("app.game.verify_files_tooltip"), command=self.verify_files_callback).create()
        return self

    @threading_wrapper
    @error_toast
    def update_callback(self):
        """Download the latest version of the game, unless it is the one installed."""
        game = InstalledGame.fetch(self.product_id.get(), self.account_path.get())
        if game.is_latest():
            self.toast.info(i18n.t("app.game.update_latest"))
            return
        game.update(self, verify=False)
        self.toast.info(i18n.t("app.game.update_success"))

    @threading_wrapper
    @error_toast
    def verify_files_callback(self):
        """Read every file of the game and download the ones that are missing or broken."""
        game = InstalledGame.fetch(self.product_id.get(), self.account_path.get())
        if game.update(self, verify=True):
            self.toast.info(i18n.t("app.game.verify_files_repaired"))
        else:
            self.toast.info(i18n.t("app.game.verify_files_intact"))
