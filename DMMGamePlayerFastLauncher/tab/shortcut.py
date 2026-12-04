import webbrowser
from pathlib import Path
from tkinter import Frame, StringVar

import customtkinter as ctk
import i18n
from component.component import (
    ButtonComponent,
    CheckBoxComponent,
    CTkProgressWindow,
    EntryComponent,
    FilePathComponent,
    LabelComponent,
    OptionMenuComponent,
    OptionMenuTupleComponent,
    PaddingComponent,
)
from component.tab_menu import TabMenuComponent
from customtkinter import CTkBaseClass, CTkButton, CTkFrame, CTkLabel, CTkOptionMenu, CTkScrollableFrame
from lib.account import Account
from lib.dgp_player import DgpPlayer
from lib.game_files import GameFiles
from lib.process_manager import Schtasks, Shortcut
from lib.thread import threading_wrapper
from lib.toast import InputError, ToastController, error_toast
from lib.transaction import Transaction
from models.setting_data import AppConfig
from models.shortcut_data import LauncherShortcutData, ShortcutData
from static.config import DataPathConfig
from static.constant import Constant
from static.env import Env
from utils.utils import children_destroy, file_create

# ===== Shortcut Sub Menu =====


class ShortcutTab(CTkFrame):
    tab: TabMenuComponent

    def __init__(self, master: CTkBaseClass):
        super().__init__(master, fg_color="transparent")
        self.tab = TabMenuComponent(self)

    def create(self):
        self.tab.create()
        self.tab.add(text=i18n.t("app.tab.create"), callback=self.create_callback)
        self.tab.add(text=i18n.t("app.tab.edit"), callback=self.edit_callback)
        # self.tab.add(text=i18n.t("app.tab.launch_create"), callback=self.launch_create_callback)
        # self.tab.add(text=i18n.t("app.tab.launch_edit"), callback=self.launch_edit_callback)
        return self

    def create_callback(self, master: CTkBaseClass):
        ShortcutCreate(master).create().pack(expand=True, fill=ctk.BOTH)

    def edit_callback(self, master: CTkBaseClass):
        ShortcutEdit(master).create().pack(expand=True, fill=ctk.BOTH)

    def launch_create_callback(self, master: CTkBaseClass):
        LauncherShortcutCreate(master).create().pack(expand=True, fill=ctk.BOTH)

    def launch_edit_callback(self, master: CTkBaseClass):
        LauncherShortcutEdit(master).create().pack(expand=True, fill=ctk.BOTH)


# ===== Shortcut Body =====


class ShortcutWriter:
    """The steps of saving a game shortcut. A step that changed something is undone when the transaction fails."""

    @staticmethod
    def write_settings(tx: Transaction, filename: str, data: ShortcutData):
        if data.product_id.get() == "":
            raise InputError(i18n.t("app.shortcut.product_id_not_entered"))
        if filename == "":
            raise InputError(i18n.t("app.shortcut.filename_not_entered"))
        if data.account_path.get() == "":
            raise InputError(i18n.t("app.shortcut.account_path_not_entered"))

        path = DataPathConfig.SHORTCUT.joinpath(filename).with_suffix(".json")
        tx.track(path)
        file_create(path, name=i18n.t("app.shortcut.filename"))
        data.write_path(path)

    @staticmethod
    def register_task(tx: Transaction, filename: str) -> Schtasks:
        task = Schtasks(filename)
        if task.check():
            tx.track(task.xml_path)
            task.set()
        return task

    @staticmethod
    def create_shortcut(tx: Transaction, name: str, icon: Path, args: list[str], target: Path | None = None):
        source = Env.DESKTOP.joinpath(name).with_suffix(".lnk")
        tx.track(source)
        Shortcut.create(source=source, target=target, args=args, icon=icon)


class ShortcutFields:
    """The input fields the create and edit tabs of a game shortcut have in common."""

    @staticmethod
    def create(master: Frame, filename: StringVar, data: ShortcutData, dgp_config: dict):
        product_ids = [x["productId"] for x in dgp_config["contents"]]
        accounts = [(x.stem, x.stem) for x in DataPathConfig.ACCOUNT.iterdir() if x.suffix == ".bytes"]
        accounts.insert(0, (Constant.ALWAYS_EXTRACT_FROM_DMM, i18n.t("app.shortcut.always_extract_from_dmm")))

        text = i18n.t("app.shortcut.filename")
        tooltip = i18n.t("app.shortcut.filename_tooltip")
        EntryComponent(master, text=text, tooltip=tooltip, required=True, variable=filename, alnum_only=True).create()
        text = i18n.t("app.shortcut.product_id")
        OptionMenuComponent(master, text=text, tooltip=i18n.t("app.shortcut.product_id_tooltip"), values=product_ids, variable=data.product_id).create()
        text = i18n.t("app.shortcut.account_path")
        OptionMenuTupleComponent(master, text=text, tooltip=i18n.t("app.shortcut.account_path_tooltip"), values=accounts, variable=data.account_path).create()

        text = i18n.t("app.shortcut.game_args")
        EntryComponent(master, text=text, tooltip=i18n.t("app.shortcut.game_args_tooltip"), variable=data.game_args).create()

        # 外部ツールの起動パス
        text = i18n.t("app.shortcut.external_tool_path")
        FilePathComponent(master, text=text, tooltip=i18n.t("app.shortcut.external_tool_path_tooltip"), variable=data.external_tool_path).create()

        CheckBoxComponent(master, text=i18n.t("app.shortcut.auto_update"), variable=data.auto_update).create()
        CheckBoxComponent(master, text=i18n.t("app.shortcut.rich_presence"), variable=data.rich_presence).create()
        CheckBoxComponent(master, text=i18n.t("app.shortcut.rich_presence_image"), variable=data.rich_presence_image).create()

    @staticmethod
    def create_unity_command_line_args_button(master: Frame):
        text = i18n.t("app.shortcut.unity_command_line_args")
        ButtonComponent(master, text=text, tooltip=i18n.t("app.shortcut.unity_command_line_args_tooltip"), command=ShortcutFields.open_unity_command_line_args).create()

    @staticmethod
    def open_unity_command_line_args():
        webbrowser.open(i18n.t("app.shortcut.unity_command_line_args_link"))


class ShortcutCreate(CTkScrollableFrame):
    toast: ToastController
    data: ShortcutData
    filename: StringVar
    dgp_config: dict

    def __init__(self, master: Frame):
        super().__init__(master, fg_color="transparent")
        self.toast = ToastController(self)
        self.data = ShortcutData()
        self.filename = StringVar()
        self.dgp_config = AppConfig.DATA.dgp_player().config()

    def create(self):
        if not self.winfo_children():
            CTkLabel(self, text=i18n.t("app.shortcut.add_detail"), justify=ctk.LEFT).pack(anchor=ctk.W)
        ShortcutFields.create(self, self.filename, self.data, self.dgp_config)

        PaddingComponent(self, height=5).create()
        text = i18n.t("app.shortcut.create_bypass_shortcut_and_save")
        ButtonComponent(self, text=text, tooltip=i18n.t("app.shortcut.create_bypass_shortcut_and_save_tooltip"), command=self.bypass_callback).create()
        text = i18n.t("app.shortcut.create_uac_shortcut_and_save")
        ButtonComponent(self, text=text, tooltip=i18n.t("app.shortcut.create_uac_shortcut_and_save_tooltip"), command=self.uac_callback).create()
        text = i18n.t("app.shortcut.create_shortcut_and_save")
        ButtonComponent(self, text=text, tooltip=i18n.t("app.shortcut.create_shortcut_and_save_tooltip"), command=self.save_callback).create()
        text = i18n.t("app.shortcut.save_only")
        ButtonComponent(self, text=text, tooltip=i18n.t("app.shortcut.save_only_tooltip"), command=self.save_only_callback).create()

        PaddingComponent(self, height=15).create()
        ShortcutFields.create_unity_command_line_args_button(self)
        return self

    @error_toast
    def bypass_callback(self):
        filename = self.filename.get()
        with Transaction() as tx:
            ShortcutWriter.write_settings(tx, filename, self.data)
            task = ShortcutWriter.register_task(tx, filename)
            game = self.data.game_info(self.dgp_config)
            ShortcutWriter.create_shortcut(tx, game.shortcut_name(filename), game.exec_path, args=["/run", "/tn", task.name], target=Env.SCHTASKS)
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def uac_callback(self):
        filename = self.filename.get()
        with Transaction() as tx:
            ShortcutWriter.write_settings(tx, filename, self.data)
            game = self.data.game_info(self.dgp_config)
            ShortcutWriter.create_shortcut(tx, game.shortcut_name(filename), game.exec_path, args=[filename])
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def save_callback(self):
        filename = self.filename.get()
        with Transaction() as tx:
            ShortcutWriter.write_settings(tx, filename, self.data)
            game = self.data.game_info(self.dgp_config)
            if game.is_administrator:
                raise InputError(i18n.t("app.shortcut.administrator_error"))
            ShortcutWriter.create_shortcut(tx, game.shortcut_name(filename), game.exec_path, args=[filename])
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def save_only_callback(self):
        with Transaction() as tx:
            ShortcutWriter.write_settings(tx, self.filename.get(), self.data)
        self.toast.info(i18n.t("app.shortcut.save_success"))


class ShortcutEdit(CTkScrollableFrame):
    toast: ToastController
    data: ShortcutData
    filename: StringVar
    dgp_config: dict
    selected: StringVar
    values: list[str]

    def __init__(self, master: Frame):
        super().__init__(master, fg_color="transparent")
        self.toast = ToastController(self)
        self.data = ShortcutData()
        self.filename = StringVar()
        self.dgp_config = AppConfig.DATA.dgp_player().config()
        self.values = [x.stem for x in DataPathConfig.SHORTCUT.iterdir() if x.suffix == ".json"]
        self.selected = StringVar()

    def create(self):
        CTkLabel(self, text=i18n.t("app.shortcut.edit_detail"), justify=ctk.LEFT).pack(anchor=ctk.W)

        LabelComponent(self, text=i18n.t("app.shortcut.file_select")).create()
        CTkOptionMenu(self, values=self.values, variable=self.selected, command=self.option_callback).pack(fill=ctk.X)

        if self.selected.get() in self.values:
            self.data = ShortcutData.from_path(self.selected_path())
            self.filename.set(self.selected.get())
            ShortcutFields.create(self, self.filename, self.data, self.dgp_config)

            PaddingComponent(self, height=5).create()
            text = i18n.t("app.shortcut.create_bypass_shortcut_and_save")
            ButtonComponent(self, text=text, tooltip=i18n.t("app.shortcut.create_bypass_shortcut_and_save_tooltip"), command=self.bypass_callback).create()
            text = i18n.t("app.shortcut.create_uac_shortcut_and_save")
            ButtonComponent(self, text=text, tooltip=i18n.t("app.shortcut.create_uac_shortcut_and_save_tooltip"), command=self.uac_callback).create()
            text = i18n.t("app.shortcut.create_shortcut_and_save")
            ButtonComponent(self, text=text, tooltip=i18n.t("app.shortcut.create_shortcut_and_save_tooltip"), command=self.save_callback).create()
            text = i18n.t("app.shortcut.save_only")
            ButtonComponent(self, text=text, tooltip=i18n.t("app.shortcut.save_only_tooltip"), command=self.save_only_callback).create()
            CTkButton(self, text=i18n.t("app.shortcut.delete"), command=self.delete_callback).pack(fill=ctk.X, pady=5)

            PaddingComponent(self, height=15).create()
            text = i18n.t("app.shortcut.verify_files")
            ButtonComponent(self, text=text, tooltip=i18n.t("app.shortcut.verify_files_tooltip"), command=self.verify_files_callback).create()

        PaddingComponent(self, height=15).create()
        ShortcutFields.create_unity_command_line_args_button(self)
        return self

    def selected_path(self) -> Path:
        return DataPathConfig.SHORTCUT.joinpath(self.selected.get()).with_suffix(".json")

    def replace_settings(self, tx: Transaction):
        """Save the settings in place of the selected ones, which may have another file name."""
        tx.track(self.selected_path())
        self.selected_path().unlink()
        ShortcutWriter.write_settings(tx, self.filename.get(), self.data)

    def select_saved(self):
        self.values.remove(self.selected.get())
        self.values.append(self.filename.get())
        self.selected.set(self.filename.get())
        self.option_callback("_")

    @error_toast
    def bypass_callback(self):
        filename = self.filename.get()
        with Transaction() as tx:
            self.replace_settings(tx)
            task = ShortcutWriter.register_task(tx, filename)
            game = self.data.game_info(self.dgp_config)
            ShortcutWriter.create_shortcut(tx, game.shortcut_name(filename), game.exec_path, args=["/run", "/tn", task.name], target=Env.SCHTASKS)
        self.select_saved()
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def uac_callback(self):
        filename = self.filename.get()
        with Transaction() as tx:
            self.replace_settings(tx)
            game = self.data.game_info(self.dgp_config)
            ShortcutWriter.create_shortcut(tx, game.shortcut_name(filename), game.exec_path, args=[filename])
        self.select_saved()
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def save_callback(self):
        filename = self.filename.get()
        with Transaction() as tx:
            self.replace_settings(tx)
            game = self.data.game_info(self.dgp_config)
            if game.is_administrator:
                raise InputError(i18n.t("app.shortcut.administrator_error"))
            ShortcutWriter.create_shortcut(tx, game.shortcut_name(filename), game.exec_path, args=[filename])
        self.select_saved()
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def save_only_callback(self):
        with Transaction() as tx:
            self.replace_settings(tx)
        self.select_saved()
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @threading_wrapper
    @error_toast
    def verify_files_callback(self):
        """Read every file of the game and download the ones that are missing or broken."""
        product_id = self.data.product_id.get()
        dgp_player = AppConfig.DATA.dgp_player()
        dgp_config = dgp_player.config()
        game = DgpPlayer.find_game(dgp_config, product_id)
        session, response = Account.from_name(self.data.account_path.get()).launch_game(product_id, game["gameType"])
        launch = response["data"]

        box = CTkProgressWindow(self).create()
        try:
            files = GameFiles.fetch(session, launch["sign"], launch["file_list_url"])
            repaired = files.update(Path(game["detail"]["path"]), verify=True, progress=box.set)
        finally:
            box.destroy()

        # The files are now the ones of the latest version
        game["detail"]["version"] = launch["latest_version"]
        dgp_player.write_config(dgp_config)
        self.toast.info(i18n.t("app.shortcut.verify_files_success", count=len(repaired)))

    @error_toast
    def delete_callback(self):
        self.selected_path().unlink()
        self.values.remove(self.selected.get())
        self.selected.set("")
        self.option_callback("_")
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def option_callback(self, _: str):
        children_destroy(self)
        self.create()


# ===== Launcher Shortcut Body =====


class LauncherShortcutWriter:
    """The steps of saving a shortcut that starts DMM GAMES PLAYER. A step that changed something is undone when the transaction fails."""

    @staticmethod
    def write_settings(tx: Transaction, filename: str, data: LauncherShortcutData):
        if filename == "":
            raise InputError(i18n.t("app.shortcut.filename_not_entered"))
        if data.account_path.get() == "":
            raise InputError(i18n.t("app.shortcut.file_not_selected"))

        path = DataPathConfig.ACCOUNT_SHORTCUT.joinpath(filename).with_suffix(".json")
        tx.track(path)
        file_create(path, name=i18n.t("app.shortcut.filename"))
        data.write_path(path)

    @staticmethod
    def create_shortcut(tx: Transaction, filename: str):
        source = Env.DESKTOP.joinpath(filename).with_suffix(".lnk")
        icon = AppConfig.DATA.dmm_game_player_program_folder.get_path().joinpath("DMMGamePlayer.exe")
        tx.track(source)
        Shortcut.create(source=source, args=[filename, "--type", "launcher"], icon=icon)


class LauncherShortcutFields:
    @staticmethod
    def create(master: Frame, filename: StringVar, data: LauncherShortcutData):
        accounts = [x.stem for x in DataPathConfig.ACCOUNT.iterdir() if x.suffix == ".bytes"]

        text = i18n.t("app.shortcut.filename")
        tooltip = i18n.t("app.shortcut.filename_tooltip")
        EntryComponent(master, text=text, tooltip=tooltip, required=True, variable=filename, alnum_only=True).create()
        text = i18n.t("app.shortcut.account_path")
        OptionMenuComponent(master, text=text, values=accounts, variable=data.account_path).create()
        text = i18n.t("app.shortcut.dgp_args")
        EntryComponent(master, text=text, tooltip=i18n.t("app.shortcut.dgp_args_tooltip"), variable=data.dgp_args).create()


class LauncherShortcutCreate(CTkScrollableFrame):
    toast: ToastController
    filename: StringVar
    data: LauncherShortcutData

    def __init__(self, master: Frame):
        super().__init__(master, fg_color="transparent")
        self.toast = ToastController(self)
        self.filename = StringVar()
        self.data = LauncherShortcutData()

    def create(self):
        CTkLabel(self, text=i18n.t("app.shortcut.account_create_detail"), justify=ctk.LEFT).pack(anchor=ctk.W)
        LauncherShortcutFields.create(self, self.filename, self.data)

        PaddingComponent(self, height=5).create()
        CTkButton(self, text=i18n.t("app.shortcut.create_shortcut_and_save"), command=self.save_callback).pack(fill=ctk.X, pady=5)
        CTkButton(self, text=i18n.t("app.shortcut.save_only"), command=self.save_only_callback).pack(fill=ctk.X, pady=5)
        return self

    @error_toast
    def save_callback(self):
        with Transaction() as tx:
            LauncherShortcutWriter.write_settings(tx, self.filename.get(), self.data)
            LauncherShortcutWriter.create_shortcut(tx, self.filename.get())
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def save_only_callback(self):
        with Transaction() as tx:
            LauncherShortcutWriter.write_settings(tx, self.filename.get(), self.data)
        self.toast.info(i18n.t("app.shortcut.save_success"))


class LauncherShortcutEdit(CTkScrollableFrame):
    toast: ToastController
    filename: StringVar
    data: LauncherShortcutData
    selected: StringVar
    values: list[str]

    def __init__(self, master: Frame):
        super().__init__(master, fg_color="transparent")
        self.toast = ToastController(self)
        self.filename = StringVar()
        self.data = LauncherShortcutData()
        self.values = [x.stem for x in DataPathConfig.ACCOUNT_SHORTCUT.iterdir() if x.suffix == ".json"]
        self.selected = StringVar()

    def create(self):
        CTkLabel(self, text=i18n.t("app.shortcut.account_edit_detail"), justify=ctk.LEFT).pack(anchor=ctk.W)

        LabelComponent(self, text=i18n.t("app.shortcut.file_select")).create()
        CTkOptionMenu(self, values=self.values, variable=self.selected, command=self.option_callback).pack(fill=ctk.X)

        if self.selected.get() in self.values:
            self.data = LauncherShortcutData.from_path(self.selected_path())
            self.filename.set(self.selected.get())
            LauncherShortcutFields.create(self, self.filename, self.data)

            PaddingComponent(self, height=5).create()
            CTkButton(self, text=i18n.t("app.shortcut.create_shortcut_and_save"), command=self.save_callback).pack(fill=ctk.X, pady=5)
            CTkButton(self, text=i18n.t("app.shortcut.save_only"), command=self.save_only_callback).pack(fill=ctk.X, pady=5)
            CTkButton(self, text=i18n.t("app.shortcut.delete"), command=self.delete_callback).pack(fill=ctk.X, pady=5)

        return self

    def selected_path(self) -> Path:
        return DataPathConfig.ACCOUNT_SHORTCUT.joinpath(self.selected.get()).with_suffix(".json")

    def replace_settings(self, tx: Transaction):
        """Save the settings in place of the selected ones, which may have another file name."""
        tx.track(self.selected_path())
        self.selected_path().unlink()
        LauncherShortcutWriter.write_settings(tx, self.filename.get(), self.data)

    def select_saved(self):
        self.values.remove(self.selected.get())
        self.values.append(self.filename.get())
        self.selected.set(self.filename.get())
        self.option_callback("_")

    @error_toast
    def save_callback(self):
        with Transaction() as tx:
            self.replace_settings(tx)
            LauncherShortcutWriter.create_shortcut(tx, self.filename.get())
        self.select_saved()
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def save_only_callback(self):
        with Transaction() as tx:
            self.replace_settings(tx)
        self.select_saved()
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def delete_callback(self):
        self.selected_path().unlink()
        self.values.remove(self.selected.get())
        self.selected.set("")
        self.option_callback("_")
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def option_callback(self, _: str):
        children_destroy(self)
        self.create()
