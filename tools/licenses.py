"""Writes the license of this project and of the installed packages into one file, which the help tab shows."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path


@dataclass(frozen=True)
class License:
    name: str
    text: str

    WIDTH = 62

    def section(self) -> str:
        delimiter = "\n\n" + ("=" * self.WIDTH) + "\n\n"
        return delimiter + self.name.center(self.WIDTH * 2 - 1) + delimiter + self.text


@dataclass(frozen=True)
class Licenses:
    licenses: list[License]

    PROJECT = "DMMGamePlayerFastLauncher"

    @classmethod
    def installed(cls, project: Path) -> Licenses:
        """The license of the project, followed by the ones of the packages of this environment."""
        licenses = [License(cls.PROJECT, project.read_text(encoding="utf-8"))]
        for distribution in sorted(metadata.distributions(), key=lambda x: x.name.lower()):
            for file in distribution.files or []:
                name = file.name.lower()
                if file.parts[0].endswith(".dist-info") and ("license" in name or "licence" in name):
                    licenses.append(License(f"{distribution.name} {distribution.version}", file.read_text(encoding="utf-8")))
        return cls(licenses)

    def write(self, output: Path) -> None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text("".join(x.section() for x in self.licenses), encoding="utf-8")


if __name__ == "__main__":
    Licenses.installed(Path(sys.argv[1])).write(Path(sys.argv[2]))
