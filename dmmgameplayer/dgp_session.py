from __future__ import annotations

import hashlib
import json
import logging
import random
from dataclasses import dataclass
from pathlib import Path

import requests
import requests.cookies
from dmmgameplayer.dgp_version import DGP5_ELECTRON_VERSION, DGP5_VERSION
from dmmgameplayer.login import Login
from requests.adapters import HTTPAdapter


class DgpSessionUtils:
    @staticmethod
    def gen_rand_hex() -> str:
        return hashlib.sha256(str(random.random()).encode()).hexdigest()

    @staticmethod
    def gen_rand_address() -> str:
        hex = DgpSessionUtils.gen_rand_hex()
        return ":".join(hex[x : x + 2] for x in range(0, 12, 2))


@dataclass(frozen=True)
class Device:
    """The PC as DMM is told about it. DMM only launches some games on a device that has been authenticated,
    so the same one has to be told on every run."""

    params: dict[str, str]

    @classmethod
    def random(cls) -> Device:
        return cls(
            {
                "mac_address": DgpSessionUtils.gen_rand_address(),
                "hdd_serial": DgpSessionUtils.gen_rand_hex(),
                "motherboard": DgpSessionUtils.gen_rand_hex(),
                "user_os": "win",
            }
        )

    @classmethod
    def of_file(cls, path: Path) -> Device:
        """The device kept in the file. The first time, it is a new one, which is kept there."""
        if path.exists():
            return cls(json.loads(path.read_text(encoding="utf-8")))
        device = cls.random()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(device.params), encoding="utf-8")
        return device


class DgpApiError(Exception):
    """A DMM GAMES PLAYER API response that is not a success (result_code 100)."""

    # The result_code a subclass stands for (API_ERROR_CODE of the official client)
    RESULT_CODE: int | None = None

    def __init__(self, response: dict):
        self.result_code: int = response["result_code"]
        self.error: str | None = response.get("error")
        super().__init__(f"{self.error} (result_code: {self.result_code})")

    @classmethod
    def from_response(cls, response: dict) -> DgpApiError:
        for error in cls.__subclasses__():
            if error.RESULT_CODE == response["result_code"]:
                return error(response)
        return cls(response)


class DgpLoginRequiredError(DgpApiError):
    RESULT_CODE = 203  # LOGIN_REQUIRED


class DgpDeviceCheckError(DgpApiError):
    RESULT_CODE = 307  # DEVICE_CHECK_FAILURE


class DgpAgreementRequiredError(DgpApiError):
    RESULT_CODE = 308  # NOT_CONSENT_AGREEMENT


class UnknownGameTypeError(ValueError):
    def __init__(self, game_type: str):
        self.game_type = game_type
        super().__init__(f"Unknown game_type: {game_type}")


def check_response(response: dict) -> dict:
    if response["result_code"] != 100:
        raise DgpApiError.from_response(response)
    return response


class DgpSession:
    """A client of the DMM GAMES PLAYER API. `actauth` holds the access token it sends.

    `device` is the PC DMM is told about. Without one it is DGP5_DEVICE_PARAMS, which is new on every run.
    """

    HEADERS: dict[str, str] = {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Upgrade-Insecure-Requests": "1",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36",
    }
    DGP5_HEADERS: dict[str, str] = {
        "Connection": "keep-alive",
        "Client-App": "DMMGamePlayer5",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-Mode": "no-cors",
        "Sec-Fetch-Dest": "empty",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "ja",
        "Priority": "u=1, i",
    }
    DGP5_DEVICE_PARAMS: dict[str, str] = Device.random().params
    LOGGER = logging.getLogger("DgpSession")
    LOG_LIMIT = 10000

    API_DGP = "https://apidgp-gameplayer.games.dmm.com{0}"
    LAUNCH_CL = API_DGP.format("/v5/r2/launch/cl")
    LAUNCH_PKG = API_DGP.format("/v5/r2/launch/pkg")
    INSTALL_CL = API_DGP.format("/v5/r2/install/cl")
    INSTALL_PKG = API_DGP.format("/v5/r2/install/pkg")
    MY_GAMES = API_DGP.format("/v5/mygames")
    MY_GAME_ADD = API_DGP.format("/v5/detail/mygame/add")
    MY_GAME_REMOVE = API_DGP.format("/v5/mygame/remove")
    UNINSTALL = API_DGP.format("/v5/uninstall")
    SEARCH = API_DGP.format("/v5/view/search")
    GAME_TYPE = API_DGP.format("/v5/gametype")
    STORE_PRODUCT = API_DGP.format("/v5/detail/product")
    STORE_BUTTON = API_DGP.format("/v5/detail/buttoninfo")
    AGREEMENT = API_DGP.format("/v5/agreement")
    AGREEMENT_CONFIRM_CL = API_DGP.format("/v5/agreement/confirm/client")
    AGREEMENT_CONFIRM_PKG = API_DGP.format("/v5/agreement/confirm/pkg")
    HARDWARE_CODE = API_DGP.format("/v5/hardwarecode")
    HARDWARE_CONF = API_DGP.format("/v5/hardwareconf")
    HARDWARE_LIST = API_DGP.format("/v5/hardwarelist")
    HARDWARE_REJECT = API_DGP.format("/v5/hardwarereject")
    USER_INFO = API_DGP.format("/v5/userinfo")
    CHECK_ACCESS_TOKEN = API_DGP.format("/v5/auth/accesstoken/check")
    ACCESS_TOKEN = API_DGP.format("/v5/auth/accesstoken/issue")
    LOGIN_URL = API_DGP.format("/v5/auth/login/url")
    SIGNED_URL = "https://cdn-gameplayer.games.dmm.com/product/*"
    WEB_LOGIN_URL = "https://accounts.dmm.com/service/oauth/=/path="
    PROXY = {}

    # How many connections to a host are kept open, which is how many files are downloaded at once
    MAX_CONNECTIONS = 32

    LAUNCH_GAME_OS = "win"
    LAUNCH_TYPE = "LIB"

    actauth: dict[str, str]
    device: dict[str, str] | None
    session: requests.Session

    def __init__(self, actauth: dict[str, str] | None = None, device: dict[str, str] | None = None):
        self.actauth = actauth or {}
        self.device = device
        self.session = requests.Session()
        self.session.mount("https://", HTTPAdapter(pool_maxsize=self.MAX_CONNECTIONS))
        self.session.cookies = requests.cookies.RequestsCookieJar()
        self.session.cookies.set("age_check_done", "0", domain=".dmm.com", path="/")
        self.session.proxies = self.PROXY

    def get_access_token(self):
        return self.actauth.get("accessToken")

    def get_headers(self):
        return self.DGP5_HEADERS | {
            "User-Agent": f"DMMGamePlayer5-Win/{DGP5_VERSION} Electron/{DGP5_ELECTRON_VERSION}",
            "Client-Version": DGP5_VERSION,
            "actauth": self.get_access_token(),
        }

    def get(self, url: str, params=None, **kwargs) -> requests.Response:
        self.LOGGER.info("params %s", params)
        res = self.session.get(url, headers=self.HEADERS, params=params, **kwargs)
        return self.logger(res)

    def post(self, url: str, json=None, **kwargs) -> requests.Response:
        self.LOGGER.info("json %s", json)
        res = self.session.post(url, headers=self.HEADERS, json=json, **kwargs)
        return self.logger(res)

    def get_dgp(self, url: str, params=None, **kwargs) -> requests.Response:
        self.LOGGER.info("params %s", params)
        res = self.session.get(url, headers=self.get_headers(), params=params, **kwargs)
        return self.logger(res)

    def post_dgp(self, url: str, json=None, **kwargs) -> requests.Response:
        self.LOGGER.info("json %s", json)
        res = self.session.post(url, headers=self.get_headers(), json=json, **kwargs)
        return self.logger(res)

    def post_device_dgp(self, url: str, json=None, **kwargs) -> requests.Response:
        json = (json or {}) | (self.device or self.DGP5_DEVICE_PARAMS)
        return self.post_dgp(url, json=json, **kwargs)

    @classmethod
    def log_text(cls, text: str) -> str:
        """The start of a response, for the log. The file list of a game is far too long a line for the log window to draw."""
        if len(text) <= cls.LOG_LIMIT:
            return text
        return f"{text[: cls.LOG_LIMIT]}... ({len(text)} characters)"

    def logger(self, res: requests.Response) -> requests.Response:
        if res.headers.get("Content-Type", "").startswith("application/json"):
            self.LOGGER.info("application/json %s", self.log_text(res.text))
        return res

    def get_login_url(self) -> str:
        """The page to log in on. It redirects to login/success?code=... when the user has logged in."""
        return check_response(self.post_dgp(self.LOGIN_URL, json={"prompt": ""}).json())["data"]["url"]

    def login(self, code: str) -> None:
        """Exchange the code of the login/success redirect for an access token."""
        res = check_response(self.post_dgp(self.ACCESS_TOKEN, json={"code": code}).json())
        self.actauth = {"accessToken": res["data"]["access_token"]}

    def login_with(self, login: Login) -> None:
        """Let the user log in, and take the access token of that login."""
        self.login(login.code(self.get_login_url()))

    def get_launch_url(self, game_type: str) -> str:
        if game_type in ["GCL", "ACL"]:
            return self.LAUNCH_CL
        if game_type in ["AMAIN", "GMAIN"]:
            return self.LAUNCH_PKG
        raise UnknownGameTypeError(game_type)

    def get_launch_payload(self, product_id: str, game_type: str) -> dict[str, str]:
        return {
            "product_id": product_id,
            "game_type": game_type,
            "game_os": self.LAUNCH_GAME_OS,
            "launch_type": self.LAUNCH_TYPE,
        }

    def launch(self, product_id: str, game_type: str) -> requests.Response:
        url = self.get_launch_url(game_type)
        payload = self.get_launch_payload(product_id, game_type)
        return self.post_device_dgp(url, json=payload)

    def get_install_url(self, game_type: str) -> str:
        if game_type in ["GCL", "ACL"]:
            return self.INSTALL_CL
        if game_type in ["AMAIN", "GMAIN"]:
            return self.INSTALL_PKG
        raise UnknownGameTypeError(game_type)

    def install(self, product_id: str, game_type: str) -> requests.Response:
        """What it takes to install the game: where its files are and the folder they go to."""
        payload = {"product_id": product_id, "game_type": game_type, "game_os": self.LAUNCH_GAME_OS}
        return self.post_device_dgp(self.get_install_url(game_type), json=payload)

    def my_games(self) -> requests.Response:
        """The games of the account's My Games."""
        return self.post_dgp(self.MY_GAMES, json={"user_os": self.LAUNCH_GAME_OS})

    def add_my_game(self, product_id: str, game_type: str) -> requests.Response:
        payload = {"product_id": product_id, "game_type": game_type, "game_os": self.LAUNCH_GAME_OS}
        return self.post_dgp(self.MY_GAME_ADD, json=payload)

    def remove_my_game(self, product_id: str, game_type: str) -> requests.Response:
        """Take the game out of My Games. DMM GAMES PLAYER lists it among the deleted games, from where it can be restored."""
        game = {"product_id": product_id, "game_type": game_type, "game_os": self.LAUNCH_GAME_OS}
        return self.post_dgp(self.MY_GAME_REMOVE, json={"my_games": [game]})

    def uninstall(self, product_id: str, game_type: str) -> requests.Response:
        """How the game is uninstalled: by its own uninstaller, or by deleting its folder."""
        payload = {"product_id": product_id, "game_type": game_type, "game_os": self.LAUNCH_GAME_OS}
        return self.post_device_dgp(self.UNINSTALL, json=payload)

    def verify_age(self) -> None:
        """Tell the API that the user is an adult, as DMM GAMES PLAYER does once its age check has been answered with yes."""
        self.session.cookies.set("age_check_done", "1", domain=".dmm.com", path="/")

    def search(self, keyword: str, adult: bool, page: int) -> requests.Response:
        """A page of the free games of the store whose title matches keyword: the adult ones, or the others."""
        if adult:
            self.verify_age()
        return self.get_dgp(self.SEARCH, params={"floor": "free", "page": str(page), "q": keyword, "isAdult": "true" if adult else "false"})

    def store_product(self, product_id: str, game_type: str) -> requests.Response:
        """What the page of the game in the store says about it."""
        payload = {"product_id": product_id, "game_type": game_type, "game_os": self.LAUNCH_GAME_OS}
        return self.post_device_dgp(self.STORE_PRODUCT, json=payload)

    def store_button(self, product_id: str, game_type: str) -> requests.Response:
        """What the button of the page of the game in the store is about: the size of the download."""
        payload = {"product_id": product_id, "game_type": game_type, "game_os": self.LAUNCH_GAME_OS}
        return self.post_device_dgp(self.STORE_BUTTON, json=payload)

    def download(self, url: str) -> bytes:
        """A file that needs no login, such as a picture of the store."""
        return self.session.get(url).content

    def game_type(self, product_id: str, floor: str, domain: str, adult: bool) -> requests.Response:
        """The game_type of a game of the store. floor and domain are the ones of its page."""
        if adult:
            self.verify_age()
        return self.post_device_dgp(self.GAME_TYPE, json={"product_id": product_id, "floor_type": floor, "domain": domain})

    def agreement(self, product_id: str) -> requests.Response:
        """The terms of use of the game."""
        return self.post_dgp(self.AGREEMENT, json={"product_id": product_id})

    def confirm_agreement(self, product_id: str, game_type: str) -> requests.Response:
        """Agree to the terms of use of the game."""
        url = self.AGREEMENT_CONFIRM_CL if self.get_install_url(game_type) == self.INSTALL_CL else self.AGREEMENT_CONFIRM_PKG
        return self.post_dgp(url, json={"product_id": product_id, "is_notification": False})

    def lunch(self, product_id: str, game_type: str) -> requests.Response:
        return self.launch(product_id, game_type)
