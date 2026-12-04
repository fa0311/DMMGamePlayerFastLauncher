import base64
import json
import logging
from dataclasses import dataclass
from pathlib import Path

import psutil
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from win32 import win32crypt

LOGGER = logging.getLogger("DgpPlayer")


class DMMAlreadyRunningException(Exception):
    def __init__(self):
        super().__init__("DMM GAMES PLAYER is running")


class DgpTokenNotFoundError(Exception):
    def __init__(self):
        super().__init__("DMM GAMES PLAYER holds no access token")


class DgpGameNotInstalledError(LookupError):
    def __init__(self, product_id: str):
        self.product_id = product_id
        super().__init__(f"{product_id} is not installed")


class DgpGameAlreadyInstalledError(Exception):
    def __init__(self, product_id: str):
        self.product_id = product_id
        super().__init__(f"{product_id} is already installed")


@dataclass(frozen=True)
class DgpPlayer:
    """The DMM GAMES PLAYER installed on this PC."""

    program_path: Path
    data_path: Path

    @property
    def config_path(self) -> Path:
        return self.data_path.joinpath("dmmgame.cnf")

    @property
    def token_path(self) -> Path:
        return self.data_path.joinpath("authAccessTokenData.enc")

    def is_running(self) -> bool:
        exe = self.program_path.joinpath("DMMGamePlayer.exe")
        for proc in psutil.process_iter():
            try:
                if Path(proc.exe()) == exe:
                    return True
            except Exception:
                pass
        return False

    def config(self) -> dict:
        """dmmgame.cnf, the list of installed games. The file does not exist until a game is installed."""
        if not self.config_path.exists():
            return {"contents": []}
        config = json.loads(self.config_path.read_text(encoding="utf-8"))
        LOGGER.info("READ dmmgame.cnf %s", config)
        return config

    def is_installed(self, product_id: str) -> bool:
        return any(game["productId"] == product_id for game in self.config()["contents"])

    def add_game(self, game: dict) -> None:
        """Add the entry of a game that has been installed to dmmgame.cnf."""
        config = self.config()
        if self.is_installed(game["productId"]):
            raise DgpGameAlreadyInstalledError(game["productId"])
        config["contents"].append(game)
        self.data_path.mkdir(parents=True, exist_ok=True)
        self.write_config(config)

    @staticmethod
    def find_game(config: dict, product_id: str) -> dict:
        """The entry of an installed game in dmmgame.cnf."""
        for game in config["contents"]:
            if game["productId"] == product_id:
                return game
        raise DgpGameNotInstalledError(product_id)

    def write_config(self, config: dict) -> None:
        self.config_path.write_text(json.dumps(config, indent=4), encoding="utf-8")

    def token(self) -> dict[str, str]:
        """The access token DMM GAMES PLAYER is logged in with. Empty when it is logged out."""
        if not self.token_path.exists():
            return {}
        # Electron safeStorage: "v10" + nonce (12 bytes) + data + mac (16 bytes)
        encrypted = self.token_path.read_bytes()
        nonce, data, mac = encrypted[3:15], encrypted[15:-16], encrypted[-16:]
        cipher = AES.new(self.aes_key(), AES.MODE_GCM, nonce)
        return json.loads(cipher.decrypt_and_verify(data, mac).decode())

    def write_token(self, token: dict[str, str]) -> None:
        nonce = get_random_bytes(12)
        cipher = AES.new(self.aes_key(), AES.MODE_GCM, nonce)
        data, mac = cipher.encrypt_and_digest(json.dumps(token).encode())
        self.token_path.write_bytes(b"v10" + nonce + data + mac)

    def aes_key(self) -> bytes:
        local_state = json.loads(self.data_path.joinpath("Local State").read_text(encoding="utf-8"))
        # The key is prefixed with "DPAPI"
        encrypted_key = base64.b64decode(local_state["os_crypt"]["encrypted_key"])[5:]
        return win32crypt.CryptUnprotectData(encrypted_key, None, None, None, 0)[1]
