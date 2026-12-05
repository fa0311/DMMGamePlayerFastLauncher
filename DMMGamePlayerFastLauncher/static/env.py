import os

import requests
from static.config import UrlConfig
from static.dump import Dump


def get_release_version(default: str) -> str:
    # The launcher must start even when GitHub is unreachable
    try:
        return requests.get(UrlConfig.RELEASE_API, timeout=5).json().get("tag_name", default)
    except Exception:
        return default


class Env(Dump):
    VERSION = "v6.5.0"
    RELEASE_VERSION = get_release_version(VERSION)

    DEVELOP: bool = os.environ.get("ENV") == "DEVELOP"
