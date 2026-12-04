from __future__ import annotations

import logging
from enum import Enum
from pathlib import Path

import typer
from lib.browser import Browser, BrowserLogin
from lib.dgp_session import DgpSession, check_response
from lib.game_files import GameFiles


class GameType(str, Enum):
    GCL = "GCL"
    ACL = "ACL"
    AMAIN = "AMAIN"
    GMAIN = "GMAIN"


def resolve(
    product_id: str = typer.Argument(..., help="DMM product ID."),
    game_type: GameType = typer.Option(GameType.GCL, "--game-type", help="DMM game type."),
    game_dir: Path | None = typer.Option(None, "--game-dir", help="Game install directory."),
    browser: Browser = typer.Option(Browser.CHROME, "--browser", case_sensitive=False, help="Browser used for login."),
    browser_arg: list[str] | None = typer.Option(None, "--browser-arg", help="Extra browser argument. Can be repeated."),
    proxy: str | None = typer.Option(None, "--proxy", help="Proxy URL for DMM API requests."),
    log_level: str = typer.Option("WARNING", "--log-level", help="Python logging level."),
):
    """Resolve and print only the game executable arguments."""
    logging.basicConfig(level=getattr(logging, log_level.upper(), logging.WARNING), format="[%(levelname)s] %(message)s")

    if proxy:
        DgpSession.PROXY["http"] = proxy
        DgpSession.PROXY["https"] = proxy

    session = DgpSession()
    BrowserLogin.login(session, browser.driver(browser_arg or []))

    response = session.launch(product_id, game_type.value).json()
    check_response(response)

    if game_dir is not None:
        game_dir.mkdir(parents=True, exist_ok=True)
        GameFiles.fetch(session, response["data"]["sign"], response["data"]["file_list_url"]).update(game_dir)

    typer.echo(response["data"].get("execute_args"))


def main():
    typer.run(resolve)


if __name__ == "__main__":
    main()
