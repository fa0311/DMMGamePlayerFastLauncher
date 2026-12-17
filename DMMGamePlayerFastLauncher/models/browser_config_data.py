import uuid
from dataclasses import dataclass, field
from tkinter import StringVar

from component.variable_base import VariableBase
from dmmgameplayer.browser import Browser, BrowserLogin
from static.config import DataPathConfig


@dataclass
class BrowserConfigData(VariableBase):
    browser: StringVar = field(default_factory=StringVar)
    profile_name: StringVar = field(default_factory=lambda: StringVar(value=uuid.uuid4().hex))

    def login(self) -> BrowserLogin:
        """The login with the browser and the profile of this config. The profile makes DMM remember the login."""
        browser = Browser(self.browser.get())
        profile = DataPathConfig.BROWSER_PROFILE.joinpath(self.profile_name.get())
        return BrowserLogin(browser, browser.profile_arguments(profile))
