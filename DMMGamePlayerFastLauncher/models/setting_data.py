from dataclasses import dataclass, field
from pathlib import Path
from tkinter import BooleanVar, DoubleVar, StringVar

from component.var import PathVar
from component.variable_base import VariableBase
from dmmgameplayer.dgp_session import DgpSession
from dmmgameplayer.game_install import ProgramRunner
from dmmgameplayer.runtime import Runtime
from lib.dgp_player import DgpPlayer
from lib.operating_system import OperatingSystem
from utils.utils import get_default_locale


@dataclass
class SettingData(VariableBase):
    last_version: StringVar = field(default_factory=lambda: StringVar(value="v0.0.0"))  # field(default_factory=lambda: StringVar(value=Env.VERSION))
    dmm_game_player_program_folder: PathVar = field(default_factory=lambda: PathVar(value=OperatingSystem.current().dgp_program_folder()))
    dmm_game_player_data_folder: PathVar = field(default_factory=lambda: PathVar(value=OperatingSystem.current().dgp_data_folder()))
    launch_prefix: StringVar = field(default_factory=lambda: StringVar(value=OperatingSystem.current().launch_prefix()))
    proton_folder: PathVar = field(default_factory=PathVar)
    proxy_all: StringVar = field(default_factory=StringVar)
    dmm_proxy_all: StringVar = field(default_factory=StringVar)
    lang: StringVar = field(default_factory=lambda: StringVar(value=get_default_locale()[0]))
    theme: StringVar = field(default_factory=lambda: StringVar(value="blue"))
    theme_font: StringVar = field(default_factory=lambda: StringVar(value="i18n"))
    appearance_mode: StringVar = field(default_factory=lambda: StringVar(value="dark"))
    window_scaling: DoubleVar = field(default_factory=lambda: DoubleVar(value=1.0))
    debug_window: BooleanVar = field(default_factory=lambda: BooleanVar(value=False))
    output_logfile: BooleanVar = field(default_factory=lambda: BooleanVar(value=False))
    mask_token: BooleanVar = field(default_factory=lambda: BooleanVar(value=True))

    def runtime(self) -> Runtime:
        """What every game and every program a game brings along is started with: the launch prefix, such as wine, or Proton."""
        proton = self.proton_folder.get()
        return OperatingSystem.current().runtime(self.launch_prefix.get().split(), Path(proton) if proton else None)

    def program_runner(self) -> ProgramRunner:
        """Runs the programs a game brings along, such as its installer."""
        return OperatingSystem.current().program_runner(self.runtime().command())

    def dgp_player(self) -> DgpPlayer:
        return DgpPlayer(self.dmm_game_player_program_folder.get_path(), self.dmm_game_player_data_folder.get_path())


@dataclass
class DeviceData(VariableBase):
    mac_address: StringVar = field(default_factory=lambda: StringVar(value=DgpSession.DGP5_DEVICE_PARAMS["mac_address"]))
    hdd_serial: StringVar = field(default_factory=lambda: StringVar(value=DgpSession.DGP5_DEVICE_PARAMS["hdd_serial"]))
    motherboard: StringVar = field(default_factory=lambda: StringVar(value=DgpSession.DGP5_DEVICE_PARAMS["motherboard"]))
    user_os: StringVar = field(default_factory=lambda: StringVar(value=DgpSession.DGP5_DEVICE_PARAMS["user_os"]))

    def update(self):
        DgpSession.DGP5_DEVICE_PARAMS = {
            "mac_address": self.mac_address.get(),
            "hdd_serial": self.hdd_serial.get(),
            "motherboard": self.motherboard.get(),
            "user_os": self.user_os.get(),
        }


class AppConfig:
    DATA: SettingData
    DEVICE: DeviceData
