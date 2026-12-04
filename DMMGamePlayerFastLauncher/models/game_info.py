from dataclasses import dataclass
from pathlib import Path

from utils.utils import get_default_locale


@dataclass(frozen=True)
class GameInfo:
    title: str
    exec_path: Path
    is_administrator: bool

    @classmethod
    def from_response(cls, game: dict, response: dict) -> "GameInfo":
        """`game` is the entry of the game in dmmgame.cnf, `response` what the launch API returned for it."""
        return cls(
            title=response["data"]["title"],
            exec_path=Path(game["detail"]["path"]).joinpath(response["data"]["exec_file_name"]),
            is_administrator=response["data"]["is_administrator"],
        )

    def shortcut_name(self, filename: str) -> str:
        """The file name of the desktop shortcut: the title of the game if the system can display it."""
        title = self.title.translate(str.maketrans("", "", r'/\:*?"<>|'))
        if get_default_locale()[1] == "cp932" or title.isascii():
            return title
        return filename
