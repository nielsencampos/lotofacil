"""The Docker image tags in the three READMEs follow the version in pyproject.toml."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]


@pytest.mark.parametrize("name", ["README.md", "README.pt-BR.md", "README.es-419.md"])
def test_image_tags_match_the_version(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    # Placeholders such as <version> do not match. In the commands the tag is the version alone:
    # not latest, and not a contest, which every data update would leave behind.
    commands = re.findall(r"ghcr\.io/nielsencampos/lotofacil:([\w.-]+)", text)
    assert commands and set(commands) == {VERSION}
    # The table of tags: <version>, <version>-c<contest> (the placeholder is translated), latest.
    table = re.findall(r"^\| `(\d[^`]*|latest)` \|", text, flags=re.MULTILINE)
    assert [re.sub(r"<\w+>$", "<contest>", tag) for tag in table] == [
        VERSION,
        f"{VERSION}-c<contest>",
        "latest",
    ]
