from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from io import BytesIO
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
from customtkinter import CTkBaseClass, CTkButton, CTkFont, CTkFrame, CTkImage, CTkLabel, CTkScrollableFrame, CTkTextbox, CTkToplevel
from dmmgameplayer.dgp_session import DgpAgreementRequiredError, DgpSession
from dmmgameplayer.game_files import GameFile, GameFiles, UpdateProgress
from dmmgameplayer.game_install import GameInstall, GameUninstall
from dmmgameplayer.game_store import GameAgreement, MyGame, StoreGame, StoreGameDetail, StoreSearch
from dmmgameplayer.installed_games import DgpGameAlreadyInstalledError, InstalledGames
from lib.account import Account
from lib.operating_system import OperatingSystem
from lib.thread import threading_wrapper
from lib.toast import InputError, ToastController, error_toast
from models.setting_data import AppConfig
from PIL import Image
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
    """Searches the free games of the store and adds them to My Games, which is what makes them installable."""

    toast: ToastController
    account_path: StringVar
    keyword: StringVar
    adult: BooleanVar
    search: StoreSearch | None
    added: set[str]
    rows: dict[str, StoreGameRow]

    def __init__(self, master: CTkBaseClass):
        super().__init__(master, fg_color="transparent")
        self.toast = ToastController(self)
        self.account_path = StringVar()
        self.keyword = StringVar()
        self.adult = BooleanVar()
        self.search = None
        self.added = set()
        self.rows = {}

    def create(self):
        CTkLabel(self, text=i18n.t("app.game.add_detail"), justify=ctk.LEFT).pack(anchor=ctk.W)
        OptionMenuComponent(self, text=i18n.t("app.shortcut.account_path"), values=Account.names(), variable=self.account_path).create()
        text = i18n.t("app.game.add_keyword")
        tooltip = i18n.t("app.game.add_keyword_tooltip")
        search = [(i18n.t("app.game.add_search"), self.search_callback)]
        EntryComponent(self, text=text, tooltip=tooltip, variable=self.keyword, command=search, submit=self.search_callback).create()
        CheckBoxComponent(self, text=i18n.t("app.game.add_adult"), variable=self.adult).create()

        if self.search is not None:
            PaddingComponent(self, height=5).create()
            CTkLabel(self, text=i18n.t("app.game.add_found", count=len(self.search.games))).pack(anchor=ctk.W)
            self.rows = {x.product_id: StoreGameRow(self, x, self.detail_callback, self.add_callback).create() for x in self.search.games}
            for product_id in self.added.intersection(self.rows):
                self.rows[product_id].added()
            if self.search.has_more():
                ButtonComponent(self, text=i18n.t("app.game.add_more"), command=self.more_callback).create()
        return self

    def session(self) -> DgpSession:
        if self.account_path.get() == "":
            raise InputError(i18n.t("app.shortcut.account_path_not_entered"))
        return Account(self.account_path.get()).valid_session()

    @error_toast
    def search_callback(self, variable: StringVar):
        session = self.session()
        self.search = StoreSearch(session, self.keyword.get(), self.adult.get())
        self.added = {x.product_id for x in MyGame.fetch(session)}
        self.more_callback()

    @error_toast
    def more_callback(self):
        assert self.search is not None
        self.search.next_page()
        children_destroy(self)
        self.create()

    @error_toast
    def detail_callback(self, game: StoreGame):
        session = self.session()
        StoreGameWindow(self, StoreGameDetail.fetch(session, game), session).create()

    @error_toast
    def add_callback(self, game: StoreGame):
        game.add_to_my_games(self.session())
        self.added.add(game.product_id)
        self.toast.info(i18n.t("app.game.add_success"))
        self.rows[game.product_id].added()


class StoreGameRow(CTkFrame):
    """A game of the store in the list of the ones that have been found."""

    game: StoreGame
    detail: Callable[[StoreGame], None]
    add: Callable[[StoreGame], None]
    add_button: CTkButton

    def __init__(self, master: Misc, game: StoreGame, detail: Callable[[StoreGame], None], add: Callable[[StoreGame], None]):
        super().__init__(master)
        self.pack(fill=ctk.X, pady=3)
        self.game = game
        self.detail = detail
        self.add = add

    def create(self):
        self.add_button = CTkButton(self, text=i18n.t("app.game.add"), command=lambda: self.add(self.game), width=0)
        self.add_button.pack(side=ctk.RIGHT, padx=(0, 10))
        CTkButton(self, text=i18n.t("app.game.add_show"), command=lambda: self.detail(self.game), width=0).pack(side=ctk.RIGHT, padx=5)
        CTkLabel(self, text=self.game.title, font=CTkFont(weight="bold"), anchor=ctk.W).pack(fill=ctk.X, padx=10, pady=(5, 0))
        CTkLabel(self, text=f"{self.game.genre}    {self.game.maker}", anchor=ctk.W).pack(fill=ctk.X, padx=10, pady=(0, 5))
        return self

    def added(self):
        self.add_button.configure(text=i18n.t("app.game.add_added"), state=ctk.DISABLED)


class StoreGameWindow(CTkToplevel):
    """What the store says about a game."""

    detail: StoreGameDetail
    session: DgpSession
    pictures: CTkFrame

    PICTURES = 2
    PICTURE_WIDTH = 300
    WRAP = 610

    def __init__(self, master: Misc, detail: StoreGameDetail, session: DgpSession):
        super().__init__(master)
        self.title(detail.game.title)
        self.geometry("680x640")
        self.detail = detail
        self.session = session

    def create(self):
        body = CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill=ctk.BOTH, expand=True, padx=10, pady=10)
        self.text(body, self.detail.game.title, CTkFont(size=20, weight="bold"))
        self.pictures = CTkFrame(body, fg_color="transparent")
        self.pictures.pack(anchor=ctk.W, pady=5)

        facts = [*self.detail.facts, (i18n.t("app.game.add_size"), CTkProgressWindow.size_text(self.detail.size))]
        self.text(body, "\n".join(f"{key}: {value}" for key, value in facts))
        for text in (self.detail.description, *self.detail.notes):
            self.text(body, text)
        for target, requirements in self.detail.requirements:
            self.text(body, i18n.t("app.game.add_requirements", target=target), CTkFont(weight="bold"))
            self.text(body, requirements)

        self.load_pictures()
        return self

    def text(self, master: Misc, text: str, font: CTkFont | None = None):
        CTkLabel(master, text=text, font=font, justify=ctk.LEFT, anchor=ctk.W, wraplength=self.WRAP).pack(fill=ctk.X, pady=5)

    @threading_wrapper
    def load_pictures(self):
        images = [Image.open(BytesIO(self.session.download(x))) for x in self.detail.pictures[: self.PICTURES]]
        # The widgets are made by the thread of the window, not by this one
        self.after(0, lambda: self.show_pictures(images))

    def show_pictures(self, images: list[Image.Image]):
        for image in images:
            size = (self.PICTURE_WIDTH, self.PICTURE_WIDTH * image.height // image.width)
            CTkLabel(self.pictures, text="", image=CTkImage(light_image=image, size=size)).pack(side=ctk.LEFT, padx=(0, 10))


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
