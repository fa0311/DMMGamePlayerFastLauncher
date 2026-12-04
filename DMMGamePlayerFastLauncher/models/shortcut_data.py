import uuid
from dataclasses import dataclass, field
from tkinter import BooleanVar, StringVar

from component.var import PathVar
from component.variable_base import VariableBase
from lib.browser import Browser, Driver
from static.config import DataPathConfig


@dataclass
class ShortcutData(VariableBase):
    product_id: StringVar = field(default_factory=StringVar)
    account_path: PathVar = field(default_factory=PathVar)
    game_args: StringVar = field(default_factory=StringVar)
    auto_update: BooleanVar = field(default_factory=lambda: BooleanVar(value=True))
    game_type: StringVar = field(default_factory=lambda: StringVar(value="GCL"))
    rich_presence: BooleanVar = field(default_factory=lambda: BooleanVar(value=True))
    rich_presence_image: BooleanVar = field(default_factory=lambda: BooleanVar(value=True))
    external_tool_path: PathVar = field(default_factory=lambda: PathVar())


@dataclass
class LauncherShortcutData(VariableBase):
    account_path: PathVar = field(default_factory=PathVar)
    dgp_args: StringVar = field(default_factory=StringVar)


@dataclass
class BrowserConfigData(VariableBase):
    browser: StringVar = field(default_factory=StringVar)
    profile_name: StringVar = field(default_factory=lambda: StringVar(value=uuid.uuid4().hex))

    def driver(self) -> Driver:
        """Start the browser with the profile of this config, so that DMM remembers the login."""
        browser = Browser(self.browser.get())
        profile = DataPathConfig.BROWSER_PROFILE.joinpath(self.profile_name.get())
        return browser.driver(browser.profile_arguments(profile))
