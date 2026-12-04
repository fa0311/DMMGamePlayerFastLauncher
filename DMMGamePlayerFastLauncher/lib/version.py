import re
from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class Version:
    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, version: str) -> "Version":
        """Parse a tag name such as v6.4.0."""
        match = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", version)
        if match is None:
            raise ValueError(f"Invalid version format: {version}")
        return cls(*map(int, match.groups()))

    def __str__(self) -> str:
        return f"v{self.major}.{self.minor}.{self.patch}"
