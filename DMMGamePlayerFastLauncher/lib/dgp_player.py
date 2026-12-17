import base64
import json
from dataclasses import dataclass
from pathlib import Path

import psutil
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from dmmgameplayer.installed_games import InstalledGames
from lib.operating_system import OperatingSystem


class DMMAlreadyRunningException(Exception):
    def __init__(self):
        super().__init__("DMM GAMES PLAYER is running")


class DgpTokenNotFoundError(Exception):
    def __init__(self):
        super().__init__("DMM GAMES PLAYER holds no access token")


@dataclass(frozen=True)
class DgpPlayer:
    """The DMM GAMES PLAYER installed on this PC."""

    program_path: Path
    data_path: Path

    @property
    def games(self) -> InstalledGames:
        return InstalledGames(self.data_path.joinpath("dmmgame.cnf"))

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
        return OperatingSystem.current().unprotect(encrypted_key)
