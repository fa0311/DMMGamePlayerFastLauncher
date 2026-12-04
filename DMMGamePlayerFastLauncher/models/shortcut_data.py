from dataclasses import dataclass, field
from tkinter import BooleanVar, StringVar

from component.var import PathVar
from component.variable_base import VariableBase
from lib.account import Account
from lib.installed_games import InstalledGames
from models.game_info import GameInfo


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

    def game_info(self, dgp_config: dict) -> GameInfo:
        """Ask DMM about the game of the shortcut. The account logs in again if its access token has expired."""
        game = InstalledGames.find_game(dgp_config, self.product_id.get())
        account = Account.from_name(self.account_path.get())
        _, response = account.launch_game(self.product_id.get(), game["gameType"])
        return GameInfo.from_response(game, response)


@dataclass
class LauncherShortcutData(VariableBase):
    account_path: PathVar = field(default_factory=PathVar)
    dgp_args: StringVar = field(default_factory=StringVar)
