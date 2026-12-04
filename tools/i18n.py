"""Check that the translations and the keys used in the code agree. Exits with 1 when they do not."""

import re
import sys
from pathlib import Path
from typing import Any

import yaml


def flatten(data: dict[str, Any], parent: str) -> set[str]:
    keys = set()
    for key, value in data.items():
        if isinstance(value, dict):
            keys |= flatten(value, f"{parent}.{key}")
        else:
            keys.add(f"{parent}.{key}")
    return keys


translations: dict[str, set[str]] = {}
for path in Path("assets/i18n").glob("*.yml"):
    for lang, data in yaml.safe_load(path.read_text(encoding="utf-8")).items():
        translations[lang] = flatten(data, "app")

used: set[str] = set()
for path in Path("DMMGamePlayerFastLauncher").rglob("*.py"):
    used |= set(re.findall(r'i18n\.t\(\s*"([a-z0-9_.]+)"', path.read_text(encoding="utf-8")))

problems = []
for lang, keys in translations.items():
    problems += [f"{lang}: {key} is used in the code but not translated" for key in sorted(used - keys)]
    problems += [f"{lang}: {key} is translated but not used in the code" for key in sorted(keys - used)]

print("\n".join(problems))
sys.exit(1 if problems else 0)
