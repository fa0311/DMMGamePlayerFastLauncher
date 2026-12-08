from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


class Runtime(ABC):
    """What the games, which are Windows programs, are started with."""

    @abstractmethod
    def command(self) -> list[str]:
        """The command a Windows program is started through. Empty where it is started as it is."""

    @abstractmethod
    def user_profile(self) -> Path:
        """%USERPROFILE% as a game sees it."""


@dataclass(frozen=True)
class Native(Runtime):
    """Windows itself."""

    launch_prefix: list[str]

    def command(self) -> list[str]:
        return self.launch_prefix

    def user_profile(self) -> Path:
        return Path(os.getenv("USERPROFILE", default=""))
