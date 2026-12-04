import uuid
from dataclasses import dataclass, field
from tkinter import StringVar

from component.variable_base import VariableBase
from lib.browser import Browser, Driver
from static.config import DataPathConfig


@dataclass
class BrowserConfigData(VariableBase):
    browser: StringVar = field(default_factory=StringVar)
    profile_name: StringVar = field(default_factory=lambda: StringVar(value=uuid.uuid4().hex))

    def driver(self) -> Driver:
        """Start the browser with the profile of this config, so that DMM remembers the login."""
        browser = Browser(self.browser.get())
        profile = DataPathConfig.BROWSER_PROFILE.joinpath(self.profile_name.get())
        return browser.driver(browser.profile_arguments(profile))
