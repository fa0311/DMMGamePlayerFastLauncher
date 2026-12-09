from __future__ import annotations

import logging
import os
import shlex
import threading
from dataclasses import dataclass
from pathlib import Path

import typer
from dmmgameplayer.browser import Browser, BrowserLogin
from dmmgameplayer.client import DMMClient
from dmmgameplayer.dgp_session import DgpAgreementRequiredError, DgpSession
from dmmgameplayer.game_files import UpdatePhase, UpdateProgress
from dmmgameplayer.game_install import PrefixProgramRunner
from dmmgameplayer.runtime import Runtime
from dmmgameplayer.wine import Proton, Wine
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
    """What the commands work with: the games of the account, and what every Windows program is started with."""

    client: DMMClient
    runtime: Runtime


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
    runtime = Wine(shlex.split(launch_prefix)) if proton is None else Proton(proton)
    # The browser keeps its profile in the data folder, so that DMM remembers the login
    login = BrowserLogin(browser, browser.profile_arguments(data_dir.joinpath("browser")) + browser_arg)
    context.obj = Launcher(DMMClient.at(data_dir, login, PrefixProgramRunner(runtime.command())), runtime)


@app.command()
def search(
    context: typer.Context,
    keyword: str = typer.Argument("", help="Part of the title of a game. Without it, every game is printed."),
    adult: bool = typer.Option(False, "--adult", help="Search the adult games instead."),
):
    """Print the product ID and the title of the free games of the store."""
    launcher: Launcher = context.obj
    for game in launcher.client.search(keyword, adult):
        typer.echo(f"{game.product_id}\t{game.title}")


@app.command()
def add(context: typer.Context, product_id: str = PRODUCT_ID, game_type: str = GAME_TYPE):
    """Add a free game to My Games."""
    launcher: Launcher = context.obj
    launcher.client.add(product_id, game_type)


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
    progress = UpdateProgress()
    try:
        with ProgressBar(progress):
            launcher.client.install(product_id, game_type, directory, progress)
    except DgpAgreementRequiredError:
        for agreement in launcher.client.agreements(product_id, game_type):
            typer.echo(f"\n{agreement.title}\n\n{agreement.text}\n")
        if not agree:
            typer.confirm(f"Do you agree to the terms of use of {product_id}?", abort=True)
        launcher.client.agree(product_id, game_type)
        with ProgressBar(progress):
            launcher.client.install(product_id, game_type, directory, progress)


@app.command()
def update(context: typer.Context, product_id: str = PRODUCT_ID):
    """Update an installed game to the latest version."""
    launcher: Launcher = context.obj
    progress = UpdateProgress()
    with ProgressBar(progress):
        launcher.client.update(product_id, progress)


@app.command()
def uninstall(context: typer.Context, product_id: str = PRODUCT_ID):
    """Uninstall an installed game: run its uninstaller with Wine, or delete its folder."""
    launcher: Launcher = context.obj
    launcher.client.uninstall(product_id)


@app.command()
def remove(context: typer.Context, product_id: str = PRODUCT_ID, game_type: str = GAME_TYPE):
    """Remove a game from My Games."""
    launcher: Launcher = context.obj
    launcher.client.remove(product_id, game_type)


@app.command()
def launch(
    context: typer.Context,
    product_id: str = PRODUCT_ID,
    update: bool = typer.Option(True, help="Update the game before it is launched."),
):
    """Launch an installed game with Wine."""
    launcher: Launcher = context.obj
    if update:
        progress = UpdateProgress()
        with ProgressBar(progress):
            launcher.client.update(product_id, progress)
    info = launcher.client.launch_info(product_id)
    info.write_drm_auth_token(launcher.runtime.user_profile())
    command = info.command(launcher.runtime.command())
    os.chdir(info.directory)
    os.execvp(command[0], command)


@app.command("device-auth")
def device_auth(
    context: typer.Context,
    name: str = typer.Option("DMMGamePlayerFastLauncher", "--name", help="The name the device gets in the list of devices of the account."),
):
    """Authenticate this device with the code DMM sends by e-mail. Needed once, when launch reports result_code 307."""
    launcher: Launcher = context.obj
    launcher.client.request_device_code()
    code = typer.prompt("Device authentication code sent to the e-mail address of the account")
    launcher.client.authenticate_device(name, code)


@app.command("list")
def list_games(context: typer.Context):
    """Print the product IDs of the installed games."""
    launcher: Launcher = context.obj
    for game in launcher.client.installed_games():
        typer.echo(game.product_id)


if __name__ == "__main__":
    app()
