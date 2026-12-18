from __future__ import annotations

import json
import logging
import os
import shlex
import threading
from dataclasses import dataclass
from pathlib import Path

import typer
from lib.browser import Browser, BrowserLogin
from lib.dgp_session import DgpAgreementRequiredError, DgpLoginRequiredError, DgpSession, check_response
from lib.game_files import GameFiles, UpdatePhase, UpdateProgress
from lib.game_install import GameInstall, GameUninstall, PrefixProgramRunner
from lib.game_store import GameAgreement, StoreSearch
from lib.installed_games import DgpGameAlreadyInstalledError, InstalledGames
from lib.runtime import Runtime
from lib.wine import DrmAuthToken, Proton, Wine
from tqdm import tqdm

app = typer.Typer(help="Install, update and launch the games of DMM GAMES on Linux, with Wine.", no_args_is_help=True)

ADULT_GAME_TYPES = ("ACL", "AMAIN")
PRODUCT_ID = typer.Argument(..., help="DMM product ID of the game.")
GAME_TYPE = typer.Option("GCL", "--game-type", help="DMM game type. ACL for an adult game.")


class ProgressBar:
    """Shows an UpdateProgress in the terminal for as long as the with block lasts."""

    INTERVAL = 0.2

    def __init__(self, progress: UpdateProgress):
        self.progress = progress
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self.show, daemon=True)

    def __enter__(self) -> ProgressBar:
        self.thread.start()
        return self

    def __exit__(self, *args) -> None:
        self.stopped.set()
        self.thread.join()

    def show(self) -> None:
        shown, bar = None, None
        while not self.stopped.wait(self.INTERVAL):
            phase, done, total = self.progress.read()
            if total == 0:
                continue
            if (phase, total) != shown:
                if bar is not None:
                    bar.close()
                description = "Checking" if phase is UpdatePhase.CHECK else "Downloading"
                shown, bar = (phase, total), tqdm(total=total, desc=description, unit="B", unit_scale=True, leave=False)
            bar.update(done - bar.n)
        if bar is not None:
            bar.close()


@dataclass(frozen=True)
class Launcher:
    """Where the CLI keeps its state, and how it logs in to DMM."""

    data_dir: Path
    browser: Browser
    browser_args: list[str]
    # What every Windows program is started with
    runtime: Runtime

    @property
    def token_path(self) -> Path:
        return self.data_dir.joinpath("token.json")

    @property
    def device_path(self) -> Path:
        return self.data_dir.joinpath("device.json")

    def use_device(self) -> None:
        """Tell DMM the same device on every run. DMM only launches some games on a device that has been authenticated."""
        if self.device_path.exists():
            DgpSession.DGP5_DEVICE_PARAMS = json.loads(self.device_path.read_text(encoding="utf-8"))
        else:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            self.device_path.write_text(json.dumps(DgpSession.DGP5_DEVICE_PARAMS), encoding="utf-8")

    @property
    def installed(self) -> InstalledGames:
        """The games the CLI has installed, in the file format of DMM GAMES PLAYER."""
        return InstalledGames(self.data_dir.joinpath("dmmgame.cnf"))

    def session(self, adult: bool = False) -> DgpSession:
        """A logged in session. The browser is only opened once the stored access token is no longer accepted.

        adult answers the age check of DMM, which the adult games ask for.
        """
        session = self.login()
        if adult:
            session.verify_age()
        return session

    def login(self) -> DgpSession:
        if self.token_path.exists():
            session = DgpSession(json.loads(self.token_path.read_text(encoding="utf-8")))
            try:
                check_response(session.post_dgp(session.USER_INFO).json())
                return session
            except DgpLoginRequiredError:
                pass
        session = DgpSession()
        profile = self.browser.profile_arguments(self.data_dir.joinpath("browser"))
        BrowserLogin.login(session, self.browser.driver(profile + self.browser_args))
        self.write_token(session.actauth)
        return session

    def write_token(self, token: dict[str, str]) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        # Only the user may read the access token
        with open(os.open(self.token_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump(token, f)


@app.callback()
def main(
    context: typer.Context,
    data_dir: Path = typer.Option(Path.home().joinpath(".dmmgameplayerfastlauncher"), "--data-dir", help="Where the login and the list of installed games are kept."),
    browser: Browser = typer.Option(Browser.CHROME, "--browser", case_sensitive=False, help="Browser used for login."),
    browser_arg: list[str] = typer.Option([], "--browser-arg", help="Extra browser argument. Can be repeated."),
    launch_prefix: str = typer.Option("wine", "--launch-prefix", envvar="DGP_LAUNCH_PREFIX", help="Command every Windows program is started through."),
    proton: Path | None = typer.Option(None, "--proton", envvar="DGP_PROTON", help="Folder of Proton. The Windows programs are started with it instead of --launch-prefix."),
    proxy: str | None = typer.Option(None, "--proxy", help="Proxy URL for DMM API requests."),
    log_level: str = typer.Option("WARNING", "--log-level", help="Python logging level."),
):
    logging.basicConfig(level=getattr(logging, log_level.upper(), logging.WARNING), format="[%(levelname)s] %(message)s")
    if proxy:
        DgpSession.PROXY["http"] = proxy
        DgpSession.PROXY["https"] = proxy
    runtime = Wine(shlex.split(launch_prefix)) if proton is None else Proton.of(proton)
    context.obj = Launcher(data_dir, browser, browser_arg, runtime)
    context.obj.use_device()


@app.command()
def search(
    context: typer.Context,
    keyword: str = typer.Argument("", help="Part of the title of a game. Without it, every game is printed."),
    adult: bool = typer.Option(False, "--adult", help="Search the adult games instead."),
):
    """Print the product ID and the title of the free games of the store."""
    launcher: Launcher = context.obj
    for game in StoreSearch.all(launcher.session(adult), keyword, adult):
        typer.echo(f"{game.product_id}\t{game.title}")


@app.command()
def add(context: typer.Context, product_id: str = PRODUCT_ID, game_type: str = GAME_TYPE):
    """Add a free game to My Games."""
    launcher: Launcher = context.obj
    check_response(launcher.session(game_type in ADULT_GAME_TYPES).add_my_game(product_id, game_type).json())


@app.command()
def install(
    context: typer.Context,
    product_id: str = PRODUCT_ID,
    game_type: str = GAME_TYPE,
    directory: Path = typer.Option(Path.home().joinpath("games"), "--directory", help="The game gets a folder of its own in here."),
    agree: bool = typer.Option(False, "--agree", help="Agree to the terms of use of the game without being asked."),
):
    """Install a game of My Games. Its external modules and installer are run with Wine."""
    launcher: Launcher = context.obj
    if launcher.installed.is_installed(product_id):
        raise DgpGameAlreadyInstalledError(product_id)
    session = launcher.session(game_type in ADULT_GAME_TYPES)
    try:
        game = GameInstall.fetch(session, product_id, game_type)
    except DgpAgreementRequiredError:
        for agreement in GameAgreement.fetch(session, product_id):
            typer.echo(f"\n{agreement.title}\n\n{agreement.text}\n")
        if not agree:
            typer.confirm(f"Do you agree to the terms of use of {product_id}?", abort=True)
        GameAgreement.confirm(session, product_id, game_type)
        game = GameInstall.fetch(session, product_id, game_type)
    progress = UpdateProgress()
    with ProgressBar(progress):
        game.download(directory, PrefixProgramRunner(launcher.runtime.command()), progress)
    launcher.installed.add_game(game.content(directory))


@app.command()
def update(context: typer.Context, product_id: str = PRODUCT_ID):
    """Update an installed game to the latest version."""
    launcher: Launcher = context.obj
    game = launcher.installed.game(product_id)
    latest = GameInstall.fetch(launcher.session(game["gameType"] in ADULT_GAME_TYPES), product_id, game["gameType"])
    if game["detail"]["version"] == latest.version:
        return
    progress = UpdateProgress()
    with ProgressBar(progress):
        latest.files().update(Path(game["detail"]["path"]), progress=progress)
    launcher.installed.set_version(product_id, latest.version)


@app.command()
def uninstall(context: typer.Context, product_id: str = PRODUCT_ID):
    """Uninstall an installed game: run its uninstaller with Wine, or delete its folder."""
    launcher: Launcher = context.obj
    game = launcher.installed.game(product_id)
    session = launcher.session(game["gameType"] in ADULT_GAME_TYPES)
    GameUninstall.fetch(session, product_id, game["gameType"]).run(Path(game["detail"]["path"]), PrefixProgramRunner(launcher.runtime.command()))
    launcher.installed.remove_game(product_id)


@app.command()
def remove(context: typer.Context, product_id: str = PRODUCT_ID, game_type: str = GAME_TYPE):
    """Remove a game from My Games."""
    launcher: Launcher = context.obj
    check_response(launcher.session(game_type in ADULT_GAME_TYPES).remove_my_game(product_id, game_type).json())


@app.command()
def launch(
    context: typer.Context,
    product_id: str = PRODUCT_ID,
    update: bool = typer.Option(True, help="Update the game before it is launched."),
):
    """Launch an installed game with Wine or Proton."""
    launcher: Launcher = context.obj
    game = launcher.installed.game(product_id)
    session = launcher.session(game["gameType"] in ADULT_GAME_TYPES)
    response = check_response(session.launch(product_id, game["gameType"]).json())["data"]
    directory = Path(game["detail"]["path"])

    if update and game["detail"]["version"] != response["latest_version"]:
        progress = UpdateProgress()
        with ProgressBar(progress):
            GameFiles.fetch(session, response["sign"], response["file_list_url"]).update(directory, progress=progress)
        launcher.installed.set_version(product_id, response["latest_version"])

    if response.get("drm_auth_token") is not None:
        DrmAuthToken.write(launcher.runtime.user_profile(), product_id, response["drm_auth_token"])

    os.chdir(directory)
    command = [*launcher.runtime.command(), response["exec_file_name"], *shlex.split(response["execute_args"])]
    os.execvp(command[0], command)


@app.command("device-auth")
def device_auth(
    context: typer.Context,
    name: str = typer.Option("DMMGamePlayerFastLauncher", "--name", help="The name the device gets in the list of devices of the account."),
):
    """Authenticate this device with the code DMM sends by e-mail. Needed once, when launch reports result_code 307."""
    launcher: Launcher = context.obj
    session = launcher.session()
    check_response(session.post_device_dgp(session.HARDWARE_CODE).json())
    code = typer.prompt("Device authentication code sent to the e-mail address of the account")
    check_response(session.post_device_dgp(session.HARDWARE_CONF, json={"hardware_name": name, "auth_code": code}).json())


@app.command("list")
def list_games(context: typer.Context):
    """Print the product IDs of the installed games."""
    launcher: Launcher = context.obj
    for game in launcher.installed.games():
        typer.echo(game["productId"])


if __name__ == "__main__":
    app()
