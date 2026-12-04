import webbrowser
from dataclasses import dataclass
from pathlib import Path
from tkinter import Frame, StringVar
from typing import Optional

import customtkinter as ctk
import i18n
from component.component import (
    ButtonComponent,
    CheckBoxComponent,
    EntryComponent,
    FilePathComponent,
    LabelComponent,
    OptionMenuComponent,
    OptionMenuTupleComponent,
    PaddingComponent,
)
from component.tab_menu import TabMenuComponent
from customtkinter import CTkBaseClass, CTkButton, CTkFrame, CTkLabel, CTkOptionMenu, CTkScrollableFrame
from lib.DGPSessionBase import check_response
from lib.DGPSessionWrap import DgpSessionWrap
from lib.process_manager import Schtasks, Shortcut
from lib.toast import ToastController, error_toast
from lib.transaction import Transaction
from models.setting_data import AppConfig
from models.shortcut_data import LauncherShortcutData, ShortcutData
from static.config import DataPathConfig
from static.constant import Constant
from static.env import Env
from utils.utils import children_destroy, file_create, get_default_locale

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


@dataclass(frozen=True)
class GameInfo:
    title: str
    exec_path: Path
    is_administrator: bool


def get_game_info(data: ShortcutData, dgp_config: dict) -> GameInfo:
    game = DgpSessionWrap.find_game(dgp_config, data.product_id.get())
    if data.account_path.get() == Constant.ALWAYS_EXTRACT_FROM_DMM:
        session = DgpSessionWrap.read_dgp()
    else:
        path = DataPathConfig.ACCOUNT.joinpath(data.account_path.get()).with_suffix(".bytes")
        session = DgpSessionWrap.read_cookies(path)
    response = check_response(session.lunch(data.product_id.get(), game["gameType"]).json())["data"]
    return GameInfo(
        title=response["title"],
        exec_path=Path(game["detail"]["path"]).joinpath(response["exec_file_name"]),
        is_administrator=response["is_administrator"],
    )


def shortcut_name(game: GameInfo, filename: str) -> str:
    """The file name of the desktop shortcut: the title of the game if the system can display it."""
    title = game.title.translate(str.maketrans("", "", r'/\:*?"<>|'))
    if get_default_locale()[1] == "cp932" or title.isascii():
        return title
    return filename


def write_settings(tx: Transaction, filename: str, data: ShortcutData):
    if data.product_id.get() == "":
        raise Exception(i18n.t("app.shortcut.product_id_not_entered"))
    if filename == "":
        raise Exception(i18n.t("app.shortcut.filename_not_entered"))
    if data.account_path.get() == "":
        raise Exception(i18n.t("app.shortcut.account_path_not_entered"))

    path = DataPathConfig.SHORTCUT.joinpath(filename).with_suffix(".json")
    tx.track(path)
    file_create(path, name=i18n.t("app.shortcut.filename"))
    data.write_path(path)


def register_task(tx: Transaction, filename: str) -> Schtasks:
    task = Schtasks(filename)
    if task.check():
        tx.track(task.xml_path)
        task.set()
    return task


def create_shortcut(tx: Transaction, name: str, icon: Path, args: list[str], target: Optional[Path] = None):
    source = Env.DESKTOP.joinpath(name).with_suffix(".lnk")
    tx.track(source)
    Shortcut().create(source=source, target=target, args=args, icon=icon)


def create_fields(master: Frame, filename: StringVar, data: ShortcutData, dgp_config: dict):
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


def open_unity_command_line_args():
    webbrowser.open(i18n.t("app.shortcut.unity_command_line_args_link"))


def create_unity_command_line_args_button(master: Frame):
    text = i18n.t("app.shortcut.unity_command_line_args")
    ButtonComponent(master, text=text, tooltip=i18n.t("app.shortcut.unity_command_line_args_tooltip"), command=open_unity_command_line_args).create()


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
        self.dgp_config = DgpSessionWrap().get_config()

    def create(self):
        if not self.winfo_children():
            CTkLabel(self, text=i18n.t("app.shortcut.add_detail"), justify=ctk.LEFT).pack(anchor=ctk.W)
        create_fields(self, self.filename, self.data, self.dgp_config)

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
        create_unity_command_line_args_button(self)
        return self

    @error_toast
    def bypass_callback(self):
        filename = self.filename.get()
        with Transaction() as tx:
            write_settings(tx, filename, self.data)
            task = register_task(tx, filename)
            game = get_game_info(self.data, self.dgp_config)
            create_shortcut(tx, shortcut_name(game, filename), game.exec_path, args=["/run", "/tn", task.name], target=Env.SCHTASKS)
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def uac_callback(self):
        filename = self.filename.get()
        with Transaction() as tx:
            write_settings(tx, filename, self.data)
            game = get_game_info(self.data, self.dgp_config)
            create_shortcut(tx, shortcut_name(game, filename), game.exec_path, args=[filename])
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def save_callback(self):
        filename = self.filename.get()
        with Transaction() as tx:
            write_settings(tx, filename, self.data)
            game = get_game_info(self.data, self.dgp_config)
            if game.is_administrator:
                raise Exception(i18n.t("app.shortcut.administrator_error"))
            create_shortcut(tx, shortcut_name(game, filename), game.exec_path, args=[filename])
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def save_only_callback(self):
        with Transaction() as tx:
            write_settings(tx, self.filename.get(), self.data)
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
        self.dgp_config = DgpSessionWrap().get_config()
        self.values = [x.stem for x in DataPathConfig.SHORTCUT.iterdir() if x.suffix == ".json"]
        self.selected = StringVar()

    def create(self):
        CTkLabel(self, text=i18n.t("app.shortcut.edit_detail"), justify=ctk.LEFT).pack(anchor=ctk.W)

        LabelComponent(self, text=i18n.t("app.shortcut.file_select")).create()
        CTkOptionMenu(self, values=self.values, variable=self.selected, command=self.option_callback).pack(fill=ctk.X)

        if self.selected.get() in self.values:
            self.data = ShortcutData.from_path(self.selected_path())
            self.filename.set(self.selected.get())
            create_fields(self, self.filename, self.data, self.dgp_config)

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
        create_unity_command_line_args_button(self)
        return self

    def selected_path(self) -> Path:
        return DataPathConfig.SHORTCUT.joinpath(self.selected.get()).with_suffix(".json")

    def replace_settings(self, tx: Transaction):
        """Save the settings in place of the selected ones, which may have another file name."""
        tx.track(self.selected_path())
        self.selected_path().unlink()
        write_settings(tx, self.filename.get(), self.data)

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
            task = register_task(tx, filename)
            game = get_game_info(self.data, self.dgp_config)
            create_shortcut(tx, shortcut_name(game, filename), game.exec_path, args=["/run", "/tn", task.name], target=Env.SCHTASKS)
        self.select_saved()
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def uac_callback(self):
        filename = self.filename.get()
        with Transaction() as tx:
            self.replace_settings(tx)
            game = get_game_info(self.data, self.dgp_config)
            create_shortcut(tx, shortcut_name(game, filename), game.exec_path, args=[filename])
        self.select_saved()
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def save_callback(self):
        filename = self.filename.get()
        with Transaction() as tx:
            self.replace_settings(tx)
            game = get_game_info(self.data, self.dgp_config)
            if game.is_administrator:
                raise Exception(i18n.t("app.shortcut.administrator_error"))
            create_shortcut(tx, shortcut_name(game, filename), game.exec_path, args=[filename])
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


# ===== Launcher Shortcut Body =====


def write_launcher_settings(tx: Transaction, filename: str, data: LauncherShortcutData):
    if filename == "":
        raise Exception(i18n.t("app.shortcut.filename_not_entered"))
    if data.account_path.get() == "":
        raise Exception(i18n.t("app.shortcut.file_not_selected"))

    path = DataPathConfig.ACCOUNT_SHORTCUT.joinpath(filename).with_suffix(".json")
    tx.track(path)
    file_create(path, name=i18n.t("app.shortcut.filename"))
    data.write_path(path)


def create_launcher_shortcut(tx: Transaction, filename: str):
    source = Env.DESKTOP.joinpath(filename).with_suffix(".lnk")
    icon = AppConfig.DATA.dmm_game_player_program_folder.get_path().joinpath("DMMGamePlayer.exe")
    tx.track(source)
    Shortcut().create(source=source, args=[filename, "--type", "launcher"], icon=icon)


def create_launcher_fields(master: Frame, filename: StringVar, data: LauncherShortcutData):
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
        create_launcher_fields(self, self.filename, self.data)

        PaddingComponent(self, height=5).create()
        CTkButton(self, text=i18n.t("app.shortcut.create_shortcut_and_save"), command=self.save_callback).pack(fill=ctk.X, pady=5)
        CTkButton(self, text=i18n.t("app.shortcut.save_only"), command=self.save_only_callback).pack(fill=ctk.X, pady=5)
        return self

    @error_toast
    def save_callback(self):
        with Transaction() as tx:
            write_launcher_settings(tx, self.filename.get(), self.data)
            create_launcher_shortcut(tx, self.filename.get())
        self.toast.info(i18n.t("app.shortcut.save_success"))

    @error_toast
    def save_only_callback(self):
        with Transaction() as tx:
            write_launcher_settings(tx, self.filename.get(), self.data)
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
            create_launcher_fields(self, self.filename, self.data)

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
        write_launcher_settings(tx, self.filename.get(), self.data)

    def select_saved(self):
        self.values.remove(self.selected.get())
        self.values.append(self.filename.get())
        self.selected.set(self.filename.get())
        self.option_callback("_")

    @error_toast
    def save_callback(self):
        with Transaction() as tx:
            self.replace_settings(tx)
            create_launcher_shortcut(tx, self.filename.get())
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
