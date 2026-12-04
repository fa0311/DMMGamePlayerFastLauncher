import concurrent.futures
import hashlib
import json
import logging
import random
from pathlib import Path
from urllib.parse import parse_qsl

import requests
import requests.cookies
from static.dgp_version import DGP5_ELECTRON_VERSION, DGP5_VERSION


def text_factory(x: bytes):
    try:
        return x.decode("utf-8")
    except Exception:
        return x


class DgpSessionUtils:
    @staticmethod
    def gen_rand_hex():
        return hashlib.sha256(str(random.random()).encode()).hexdigest()

    @staticmethod
    def gen_rand_address():
        hex = DgpSessionUtils.gen_rand_hex()
        address = ""
        for x in range(12):
            address += hex[x]
            if x % 2 == 1:
                address += ":"
        return address[:-1]


class DgpApiError(Exception):
    """A DMM GAMES PLAYER API response that is not a success (result_code 100)."""

    # The result_code a subclass stands for (API_ERROR_CODE of the official client)
    RESULT_CODE: int | None = None

    def __init__(self, response: dict):
        self.result_code: int = response["result_code"]
        self.error: str | None = response.get("error")
        super().__init__(f"{self.error} (result_code: {self.result_code})")

    @classmethod
    def from_response(cls, response: dict) -> "DgpApiError":
        for error in cls.__subclasses__():
            if error.RESULT_CODE == response["result_code"]:
                return error(response)
        return cls(response)


class DgpLoginRequiredError(DgpApiError):
    RESULT_CODE = 203  # LOGIN_REQUIRED


class DgpDeviceCheckError(DgpApiError):
    RESULT_CODE = 307  # DEVICE_CHECK_FAILURE


def check_response(response: dict) -> dict:
    if response["result_code"] != 100:
        raise DgpApiError.from_response(response)
    return response


class DMMAlreadyRunningException(Exception):
    def __init__(self):
        super().__init__("DMM GAMES PLAYER is running")


class DgpConfigNotFoundError(FileNotFoundError):
    """dmmgame.cnf, which DMM GAMES PLAYER creates once a game is installed, does not exist."""

    def __init__(self, path: Path):
        self.path = path
        super().__init__(f"{path} does not exist")


class DgpGameNotInstalledError(LookupError):
    def __init__(self, product_id: str):
        self.product_id = product_id
        super().__init__(f"{product_id} is not installed")


class DgpSessionBase:
    DGP5_DATA_PATH = Path(".")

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
    DGP5_DEVICE_PARAMS: dict[str, str] = {
        "mac_address": DgpSessionUtils.gen_rand_address(),
        "hdd_serial": DgpSessionUtils.gen_rand_hex(),
        "motherboard": DgpSessionUtils.gen_rand_hex(),
        "user_os": "win",
    }
    DATA_DESCR: str = "DMMGamePlayerFastLauncher"
    LOGGER = logging.getLogger("DgpSessionBase")

    API_DGP = "https://apidgp-gameplayer.games.dmm.com{0}"
    LAUNCH_CL = API_DGP.format("/v5/r2/launch/cl")
    LAUNCH_PKG = API_DGP.format("/v5/launch/pkg")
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

    LAUNCH_GAME_OS = "win"
    LAUNCH_TYPE = "LIB"

    actauth: dict[str, str]
    session: requests.Session

    def __init__(self):
        self.actauth = {}
        self.session = requests.Session()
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
        json = (json or {}) | self.DGP5_DEVICE_PARAMS
        return self.post_dgp(url, json=json, **kwargs)

    def logger(self, res: requests.Response) -> requests.Response:
        if res.headers.get("Content-Type", "").startswith("application/json"):
            self.LOGGER.info("application/json %s", res.text)
        return res

    def get_login_url(self) -> str:
        """The page to log in on. It redirects to login/success?code=... when the user has logged in."""
        return check_response(self.post_dgp(self.LOGIN_URL, json={"prompt": ""}).json())["data"]["url"]

    def login(self, code: str) -> None:
        """Exchange the code of the login/success redirect for an access token."""
        res = check_response(self.post_dgp(self.ACCESS_TOKEN, json={"code": code}).json())
        self.actauth = {"accessToken": res["data"]["access_token"]}

    def get_launch_url(self, game_type: str) -> str:
        if game_type in ["GCL", "ACL"]:
            return self.LAUNCH_CL
        if game_type in ["AMAIN", "GMAIN"]:
            return self.LAUNCH_PKG
        raise Exception("Unknown game_type: " + game_type)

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

    def lunch(self, product_id: str, game_type: str) -> requests.Response:
        return self.launch(product_id, game_type)

    def download(self, sign: str, filelist_url: str, output: Path):
        sign_dict = dict(parse_qsl(sign.replace(";", "&")))
        signed = {
            "Policy": sign_dict["CloudFront-Policy"],
            "Signature": sign_dict["CloudFront-Signature"],
            "Key-Pair-Id": sign_dict["CloudFront-Key-Pair-Id"],
        }
        url = self.API_DGP.format(filelist_url)
        data = self.get_dgp(url).json()
        file_list = data["data"]["file_list"]

        def download_save(file: dict) -> tuple[int, dict]:
            path = output.joinpath(file["local_path"][1:])
            content = self.get(data["data"]["domain"] + "/" + file["path"], params=signed).content
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "wb") as f:
                f.write(content)
            return file["size"], file

        def check_sum(file: dict) -> tuple[bool, dict]:
            path = output.joinpath(file["local_path"][1:])
            if not file["check_hash_flg"]:
                return True, file
            if file["force_delete_flg"]:
                if path.exists():
                    path.unlink()
                return True, file
            if not path.exists():
                return False, file
            try:
                with open(path, "rb") as f:
                    content = f.read()
                return file["hash"] == hashlib.md5(content).hexdigest(), file
            except Exception:
                return False, file

        if len(file_list) == 0:
            return

        check_count = 0
        check_failed_list: list[dict] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            tasks = [pool.submit(check_sum, x) for x in file_list]
            for task in concurrent.futures.as_completed(tasks):
                res, file = task.result()
                check_count += 1
                if not res:
                    check_failed_list.append(file)
                yield check_count / len(file_list), file

        yield 0, None

        if len(check_failed_list) == 0:
            return

        check_failed_list = sorted(check_failed_list, key=lambda x: x["size"], reverse=True)
        download_max_size = sum([x["size"] for x in check_failed_list])
        download_size = 0
        download_count = 0

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            tasks = [pool.submit(download_save, x) for x in check_failed_list]
            for task in concurrent.futures.as_completed(tasks):
                size, file = task.result()
                download_size += size
                download_count += 1
                if download_max_size > 0:
                    yield download_size / download_max_size, file
                else:
                    yield download_count / len(check_failed_list), file

    def get_config(self) -> dict:
        path = self.DGP5_DATA_PATH.joinpath("dmmgame.cnf")
        try:
            config = path.read_text(encoding="utf-8")
        except FileNotFoundError as e:
            raise DgpConfigNotFoundError(path) from e
        res = json.loads(config)
        self.LOGGER.info("READ dmmgame.cnf %s", res)
        return res

    @staticmethod
    def find_game(config: dict, product_id: str) -> dict:
        """The entry of an installed game in dmmgame.cnf."""
        for game in config["contents"]:
            if game["productId"] == product_id:
                return game
        raise DgpGameNotInstalledError(product_id)

    def set_config(self, config):
        with open(self.DGP5_DATA_PATH.joinpath("dmmgame.cnf"), "w", encoding="utf-8") as f:
            f.write(json.dumps(config, indent=4))

    def split_encrypted_data(self, encrypted_data: bytes) -> tuple[bytes, bytes, bytes, bytes]:
        return (
            encrypted_data[0:3],
            encrypted_data[3:15],
            encrypted_data[15:-16],
            encrypted_data[-16:],
        )

    def join_encrypted_data(self, v10: bytes, nonce: bytes, data: bytes, mac: bytes) -> bytes:
        return v10 + nonce + data + mac
