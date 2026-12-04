from pathlib import Path
from tkinter import StringVar

import customtkinter as ctk
import i18n
from component.component import ButtonComponent, CTkProgressWindow, OptionMenuComponent, OptionMenuTupleComponent, PaddingComponent
from customtkinter import CTkBaseClass, CTkLabel, CTkScrollableFrame
from lib.account import Account
from lib.dgp_player import DgpPlayer
from lib.game_files import GameFiles, UpdateProgress
from lib.thread import threading_wrapper
from lib.toast import InputError, ToastController, error_toast
from models.setting_data import AppConfig
from static.config import DataPathConfig
from static.constant import Constant


class GameTab(CTkScrollableFrame):
    """Verifies the files of an installed game."""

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

        CTkLabel(self, text=i18n.t("app.game.verify_files_detail"), justify=ctk.LEFT).pack(anchor=ctk.W)
        text = i18n.t("app.shortcut.product_id")
        OptionMenuComponent(self, text=text, tooltip=i18n.t("app.shortcut.product_id_tooltip"), values=product_ids, variable=self.product_id).create()
        text = i18n.t("app.shortcut.account_path")
        OptionMenuTupleComponent(self, text=text, tooltip=i18n.t("app.game.account_path_tooltip"), values=accounts, variable=self.account_path).create()

        PaddingComponent(self, height=5).create()
        ButtonComponent(self, text=i18n.t("app.game.verify_files"), command=self.verify_files_callback).create()
        return self

    @threading_wrapper
    @error_toast
    def verify_files_callback(self):
        """Read every file of the game and download the ones that are missing or broken."""
        product_id = self.product_id.get()
        if product_id == "":
            raise InputError(i18n.t("app.shortcut.product_id_not_entered"))
        dgp_player = AppConfig.DATA.dgp_player()
        dgp_config = dgp_player.config()
        game = DgpPlayer.find_game(dgp_config, product_id)
        session, response = Account.from_name(self.account_path.get()).launch_game(product_id, game["gameType"])
        launch = response["data"]

        progress = UpdateProgress()
        box = CTkProgressWindow(self, progress).create()
        try:
            files = GameFiles.fetch(session, launch["sign"], launch["file_list_url"])
            repaired = files.update(Path(game["detail"]["path"]), verify=True, progress=progress)
        finally:
            box.destroy()

        # The files are now the ones of the latest version
        game["detail"]["version"] = launch["latest_version"]
        dgp_player.write_config(dgp_config)
        self.toast.info(i18n.t("app.game.verify_files_success", count=len(repaired)))
