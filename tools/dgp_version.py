"""Update DGP5_VERSION / DGP5_ELECTRON_VERSION to the latest official DMM GAMES PLAYER.

Prints "version=..." and "electron=..." when the file was updated, nothing otherwise.
Requires 7z.
"""

import re
import subprocess
import tempfile
import urllib.request
from pathlib import Path

LATEST = "https://apidgp-gameplayer.games.dmm.com/archive/latest?app=dgp5win"
TARGET = Path(__file__).parent.parent.joinpath("DMMGamePlayerFastLauncher/lib/DGPSessionBase.py")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def latest_installer() -> tuple[str, str]:
    try:
        urllib.request.build_opener(NoRedirect).open(LATEST)
    except urllib.error.HTTPError as e:
        url = e.headers["Location"]
        return re.search(r"Setup-(\d+\.\d+\.\d+)\.exe", url).group(1), url
    raise Exception("redirect expected")


def electron_version(url: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        setup = Path(tmp).joinpath("setup.exe")
        urllib.request.urlretrieve(url, setup)
        subprocess.run(["7z", "x", "-y", f"-o{tmp}", str(setup), "$PLUGINSDIR/app-64.7z"], check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["7z", "x", "-y", f"-o{tmp}", str(Path(tmp).joinpath("$PLUGINSDIR/app-64.7z")), "DMMGamePlayer.exe"], check=True, stdout=subprocess.DEVNULL)
        exe = Path(tmp).joinpath("DMMGamePlayer.exe").read_bytes()
    return re.search(rb"Chrome/[\d.]+ Electron/(\d+\.\d+\.\d+)", exe).group(1).decode()


source = TARGET.read_text(encoding="utf-8")
current = re.search(r'DGP5_VERSION: str = "(.+)"', source).group(1)
version, url = latest_installer()

if version != current:
    electron = electron_version(url)
    source = re.sub(r'(DGP5_VERSION: str = )".+"', rf'\1"{version}"', source)
    source = re.sub(r'(DGP5_ELECTRON_VERSION: str = )".+"', rf'\1"{electron}"', source)
    TARGET.write_text(source, encoding="utf-8", newline="\n")
    print(f"version={version}")
    print(f"electron={electron}")
