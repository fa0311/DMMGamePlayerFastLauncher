from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from tkinter import BooleanVar, Misc, StringVar

import customtkinter as ctk
import i18n
from component.component import (
    ButtonComponent,
    CheckBoxComponent,
    ConfirmWindow,
    CTkProgressWindow,
    DirectoryPathComponent,
    EntryComponent,
    OptionMenuComponent,
    OptionMenuTupleComponent,
    PaddingComponent,
)
from component.tab_menu import TabMenuComponent
from component.var import PathVar
from customtkinter import CTkBaseClass, CTkButton, CTkFrame, CTkLabel, CTkScrollableFrame, CTkTextbox, CTkToplevel
from lib.account import Account
from lib.dgp_session import DgpAgreementRequiredError, DgpSession
from lib.game_files import GameFile, GameFiles, UpdateProgress
from lib.game_install import GameInstall, GameUninstall
from lib.game_store import GameAgreement, MyGame, StoreGame
from lib.installed_games import DgpGameAlreadyInstalledError, InstalledGames
from lib.operating_system import OperatingSystem
from lib.thread import threading_wrapper
from lib.toast import InputError, ToastController, error_toast
from models.setting_data import AppConfig
from utils.utils import children_destroy


@dataclass(frozen=True)
class InstalledGame:
    """A game DMM GAMES PLAYER has installed, along with what the launch API says about its latest version."""

    games: InstalledGames
    game: dict
    session: DgpSession
    launch: dict

    @classmethod
    def fetch(cls, product_id: str, account_name: str) -> InstalledGame:
        if product_id == "":
            raise InputError(i18n.t("app.shortcut.product_id_not_entered"))
        if account_name == "":
            raise InputError(i18n.t("app.shortcut.account_path_not_entered"))
        games = AppConfig.DATA.dgp_player().games
        game = games.game(product_id)
        session, response = Account(account_name).launch_game(product_id, game["gameType"])
        return cls(games, game, session, response["data"])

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
        self.games.set_version(self.game["productId"], self.launch["latest_version"])
        return downloaded


class GameTab(CTkFrame):
    tab: TabMenuComponent

    def __init__(self, master: CTkBaseClass):
        super().__init__(master, fg_color="transparent")
        self.tab = TabMenuComponent(self)

    def create(self):
        self.tab.create()
        self.tab.add(text=i18n.t("app.tab.game_add"), callback=self.add_callback)
        self.tab.add(text=i18n.t("app.tab.game_install"), callback=self.install_callback)
        self.tab.add(text=i18n.t("app.tab.game_update"), callback=self.update_callback)
        self.tab.add(text=i18n.t("app.tab.game_uninstall"), callback=self.uninstall_callback)
        self.tab.add(text=i18n.t("app.tab.game_remove"), callback=self.remove_callback)
        return self

    def update_callback(self, master: CTkBaseClass):
        GameUpdateTab(master).create().pack(expand=True, fill=ctk.BOTH)

    def install_callback(self, master: CTkBaseClass):
        GameInstallTab(master).create().pack(expand=True, fill=ctk.BOTH)

    def add_callback(self, master: CTkBaseClass):
        GameAddTab(master).create().pack(expand=True, fill=ctk.BOTH)

    def uninstall_callback(self, master: CTkBaseClass):
        GameUninstallTab(master).create().pack(expand=True, fill=ctk.BOTH)

    def remove_callback(self, master: CTkBaseClass):
        GameRemoveTab(master).create().pack(expand=True, fill=ctk.BOTH)


class GameUpdateTab(CTkScrollableFrame):
    """Updates or verifies an installed game without launching it."""

    toast: ToastController
    product_id: StringVar
    account_path: StringVar

    def __init__(self, master: CTkBaseClass):
        super().__init__(master, fg_color="transparent")
        self.toast = ToastController(self)
        self.product_id = StringVar()
        self.account_path = StringVar()

    def create(self):
        product_ids = [x["productId"] for x in AppConfig.DATA.dgp_player().games.games()]
        accounts = Account.names()

        CTkLabel(self, text=i18n.t("app.game.detail"), justify=ctk.LEFT).pack(anchor=ctk.W)
        text = i18n.t("app.shortcut.product_id")
        OptionMenuComponent(self, text=text, tooltip=i18n.t("app.shortcut.product_id_tooltip"), values=product_ids, variable=self.product_id).create()
        text = i18n.t("app.shortcut.account_path")
        OptionMenuComponent(self, text=text, tooltip=i18n.t("app.game.account_path_tooltip"), values=accounts, variable=self.account_path).create()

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


class GameInstallTab(CTkScrollableFrame):
    """Installs a game of My Games the way DMM GAMES PLAYER does, so that neither needs the other to have done it."""

    toast: ToastController
    account_path: StringVar
    games: list[MyGame]
    product_id: StringVar
    directory: PathVar

    def __init__(self, master: CTkBaseClass):
        super().__init__(master, fg_color="transparent")
        self.toast = ToastController(self)
        self.account_path = StringVar()
        self.games = []
        self.product_id = StringVar()
        self.directory = PathVar(value=OperatingSystem.current().games_folder())

    def create(self):
        accounts = Account.names()
        games = [(x.product_id, x.title) for x in self.games]

        CTkLabel(self, text=i18n.t("app.game.install_detail"), justify=ctk.LEFT).pack(anchor=ctk.W)
        text = i18n.t("app.shortcut.account_path")
        tooltip = i18n.t("app.game.install_account_path_tooltip")
        OptionMenuComponent(self, text=text, tooltip=tooltip, values=accounts, variable=self.account_path, command=self.select_callback).create()

        if games:
            OptionMenuTupleComponent(self, text=i18n.t("app.game.install_game"), values=games, variable=self.product_id).create()
            text = i18n.t("app.game.install_directory")
            DirectoryPathComponent(self, text=text, tooltip=i18n.t("app.game.install_directory_tooltip"), variable=self.directory, required=True).create()
            PaddingComponent(self, height=5).create()
            ButtonComponent(self, text=i18n.t("app.game.install"), command=self.install_callback).create()
        return self

    @error_toast
    def select_callback(self, value: str):
        """List the games of the account that are installed on a PC, as opposed to the ones played in a browser."""
        self.games = MyGame.fetch(Account(self.account_path.get()).valid_session())
        self.product_id.set("")
        children_destroy(self)
        self.create()

    @threading_wrapper
    @error_toast
    def install_callback(self):
        if self.product_id.get() == "":
            raise InputError(i18n.t("app.game.install_game_not_selected"))
        if self.directory.get() == "":
            raise InputError(i18n.t("app.game.install_directory_not_entered"))
        game = next(x for x in self.games if x.product_id == self.product_id.get())
        base = self.directory.get_path()

        dgp_player = AppConfig.DATA.dgp_player()
        if dgp_player.is_running():
            # It keeps dmmgame.cnf in memory and would write it back without the game
            raise InputError(i18n.t("app.game.install_dmm_running"))
        if dgp_player.games.is_installed(game.product_id):
            raise DgpGameAlreadyInstalledError(game.product_id)

        session = Account(self.account_path.get()).valid_session()
        try:
            install = GameInstall.fetch(session, game.product_id, game.game_type)
        except DgpAgreementRequiredError:
            if not AgreementWindow(self, GameAgreement.fetch(session, game.product_id)).create().ask():
                raise InputError(i18n.t("app.game.install_agreement_declined")) from None
            GameAgreement.confirm(session, game.product_id, game.game_type)
            install = GameInstall.fetch(session, game.product_id, game.game_type)
        progress = UpdateProgress()
        box = CTkProgressWindow(self, progress).create()
        try:
            install.download(base, AppConfig.DATA.program_runner(), progress)
        finally:
            box.destroy()
        dgp_player.games.add_game(install.content(base))
        self.toast.info(i18n.t("app.game.install_success"))


class AgreementWindow(CTkToplevel):
    """Shows the terms of use of a game and asks whether the user agrees to them."""

    agreements: list[GameAgreement]
    answered: threading.Event
    agreed: bool

    def __init__(self, master: Misc, agreements: list[GameAgreement]):
        super().__init__(master)
        self.title(i18n.t("app.game.agreement"))
        self.geometry("640x520")
        self.agreements = agreements
        self.answered = threading.Event()
        self.agreed = False
        self.protocol("WM_DELETE_WINDOW", lambda: self.answer(False))

    def create(self):
        CTkLabel(self, text=i18n.t("app.game.agreement_detail"), justify=ctk.LEFT).pack(anchor=ctk.W, padx=10, pady=5)
        buttons = CTkFrame(self, fg_color="transparent")
        buttons.pack(side=ctk.BOTTOM, fill=ctk.X, pady=10)
        CTkButton(buttons, text=i18n.t("app.game.agreement_agree"), command=lambda: self.answer(True)).pack(side=ctk.LEFT, fill=ctk.X, expand=True, padx=10)
        CTkButton(buttons, text=i18n.t("app.game.agreement_decline"), command=lambda: self.answer(False)).pack(side=ctk.LEFT, fill=ctk.X, expand=True, padx=10)
        box = CTkTextbox(self)
        box.pack(fill=ctk.BOTH, expand=True, padx=10)
        box.insert("0.0", "\n\n".join(f"{x.title}\n\n{x.text}" for x in self.agreements))
        box.configure(state=ctk.DISABLED)
        return self

    def answer(self, agreed: bool):
        self.agreed = agreed
        self.answered.set()
        self.destroy()

    def ask(self) -> bool:
        """Wait until the user has answered. To be called from another thread than the one of the window."""
        self.answered.wait()
        return self.agreed


class GameAddTab(CTkScrollableFrame):
    """Adds a free game of the store to My Games, which is what makes it installable."""

    toast: ToastController
    account_path: StringVar
    keyword: StringVar
    adult: BooleanVar
    games: list[StoreGame]
    product_id: StringVar

    def __init__(self, master: CTkBaseClass):
        super().__init__(master, fg_color="transparent")
        self.toast = ToastController(self)
        self.account_path = StringVar()
        self.keyword = StringVar()
        self.adult = BooleanVar()
        self.games = []
        self.product_id = StringVar()

    def create(self):
        accounts = Account.names()
        games = [(x.product_id, x.title) for x in self.games]

        CTkLabel(self, text=i18n.t("app.game.add_detail"), justify=ctk.LEFT).pack(anchor=ctk.W)
        OptionMenuComponent(self, text=i18n.t("app.shortcut.account_path"), values=accounts, variable=self.account_path).create()
        text = i18n.t("app.game.add_keyword")
        search = [(i18n.t("app.game.add_search"), self.search_callback)]
        EntryComponent(self, text=text, tooltip=i18n.t("app.game.add_keyword_tooltip"), variable=self.keyword, required=True, command=search).create()
        CheckBoxComponent(self, text=i18n.t("app.game.add_adult"), variable=self.adult).create()

        if games:
            OptionMenuTupleComponent(self, text=i18n.t("app.game.install_game"), values=games, variable=self.product_id).create()
            PaddingComponent(self, height=5).create()
            ButtonComponent(self, text=i18n.t("app.game.add"), command=self.add_callback).create()
        return self

    @error_toast
    def search_callback(self, variable: StringVar):
        if self.account_path.get() == "":
            raise InputError(i18n.t("app.shortcut.account_path_not_entered"))
        if self.keyword.get() == "":
            raise InputError(i18n.t("app.game.add_keyword_not_entered"))
        session = Account(self.account_path.get()).valid_session()
        self.games = StoreGame.search(session, self.keyword.get(), self.adult.get())
        self.product_id.set("")
        children_destroy(self)
        self.create()
        if not self.games:
            self.toast.info(i18n.t("app.game.add_not_found"))

    @error_toast
    def add_callback(self):
        if self.product_id.get() == "":
            raise InputError(i18n.t("app.game.install_game_not_selected"))
        game = next(x for x in self.games if x.product_id == self.product_id.get())
        game.add_to_my_games(Account(self.account_path.get()).valid_session())
        self.toast.info(i18n.t("app.game.add_success"))


class GameUninstallTab(CTkScrollableFrame):
    """Uninstalls a game the way DMM GAMES PLAYER does."""

    toast: ToastController
    product_id: StringVar
    account_path: StringVar

    def __init__(self, master: CTkBaseClass):
        super().__init__(master, fg_color="transparent")
        self.toast = ToastController(self)
        self.product_id = StringVar()
        self.account_path = StringVar()

    def create(self):
        product_ids = [x["productId"] for x in AppConfig.DATA.dgp_player().games.games()]

        CTkLabel(self, text=i18n.t("app.game.uninstall_detail"), justify=ctk.LEFT).pack(anchor=ctk.W)
        text = i18n.t("app.shortcut.product_id")
        OptionMenuComponent(self, text=text, tooltip=i18n.t("app.shortcut.product_id_tooltip"), values=product_ids, variable=self.product_id).create()
        text = i18n.t("app.shortcut.account_path")
        OptionMenuComponent(self, text=text, tooltip=i18n.t("app.game.uninstall_account_path_tooltip"), values=Account.names(), variable=self.account_path).create()

        PaddingComponent(self, height=5).create()
        ButtonComponent(self, text=i18n.t("app.game.uninstall"), command=self.confirm_callback).create()
        return self

    @error_toast
    def confirm_callback(self):
        if self.product_id.get() == "":
            raise InputError(i18n.t("app.shortcut.product_id_not_entered"))
        if self.account_path.get() == "":
            raise InputError(i18n.t("app.shortcut.account_path_not_entered"))
        ConfirmWindow(self, command=self.uninstall_callback, text=i18n.t("app.game.uninstall_confirm")).create()

    @threading_wrapper
    @error_toast
    def uninstall_callback(self):
        dgp_player = AppConfig.DATA.dgp_player()
        if dgp_player.is_running():
            # It keeps dmmgame.cnf in memory and would write it back with the game
            raise InputError(i18n.t("app.game.uninstall_dmm_running"))
        game = dgp_player.games.game(self.product_id.get())
        session = Account(self.account_path.get()).valid_session()
        GameUninstall.fetch(session, game["productId"], game["gameType"]).run(Path(game["detail"]["path"]), AppConfig.DATA.program_runner())
        dgp_player.games.remove_game(game["productId"])
        # The widgets are rebuilt by the thread of the window, not by this one
        self.after(0, self.uninstalled_callback)

    def uninstalled_callback(self):
        """Show the games that are left."""
        self.product_id.set("")
        children_destroy(self)
        self.create()
        self.toast.info(i18n.t("app.game.uninstall_success"))


class GameRemoveTab(CTkScrollableFrame):
    """Removes a game from My Games."""

    toast: ToastController
    account_path: StringVar
    games: list[MyGame]
    product_id: StringVar

    def __init__(self, master: CTkBaseClass):
        super().__init__(master, fg_color="transparent")
        self.toast = ToastController(self)
        self.account_path = StringVar()
        self.games = []
        self.product_id = StringVar()

    def create(self):
        games = [(x.product_id, x.title) for x in self.games]

        CTkLabel(self, text=i18n.t("app.game.remove_detail"), justify=ctk.LEFT).pack(anchor=ctk.W)
        text = i18n.t("app.shortcut.account_path")
        tooltip = i18n.t("app.game.install_account_path_tooltip")
        OptionMenuComponent(self, text=text, tooltip=tooltip, values=Account.names(), variable=self.account_path, command=self.select_callback).create()

        if games:
            OptionMenuTupleComponent(self, text=i18n.t("app.game.install_game"), values=games, variable=self.product_id).create()
            PaddingComponent(self, height=5).create()
            ButtonComponent(self, text=i18n.t("app.game.remove"), command=self.remove_callback).create()
        return self

    @error_toast
    def select_callback(self, value: str):
        self.games = MyGame.fetch(Account(self.account_path.get()).valid_session())
        self.product_id.set("")
        children_destroy(self)
        self.create()

    @error_toast
    def remove_callback(self):
        if self.product_id.get() == "":
            raise InputError(i18n.t("app.game.install_game_not_selected"))
        game = next(x for x in self.games if x.product_id == self.product_id.get())
        if AppConfig.DATA.dgp_player().games.is_installed(game.product_id):
            raise InputError(i18n.t("app.game.remove_installed"))
        game.remove(Account(self.account_path.get()).valid_session())
        self.games.remove(game)
        self.product_id.set("")
        children_destroy(self)
        self.create()
        self.toast.info(i18n.t("app.game.remove_success"))
