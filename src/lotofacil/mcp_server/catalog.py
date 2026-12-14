"""Table and column descriptions for the MCP server, read from the dbt yml files.

The yml files hold every description in English (`description`), Brazilian Portuguese
(`config.meta.description_pt_br`) and Latin American Spanish (`config.meta.description_es_419`),
the same source as docs/DATA_DICTIONARY.md. PostgreSQL comments only carry the English text, so
the server reads the yml to offer all three. A text missing
in the chosen language falls back to English.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
MODELS = ROOT / "dbt" / "models"
LAYERS = ("gold", "silver")
LANGUAGES = ("en", "pt-BR", "es-419")
# The config.meta key of each translation.
META_KEYS = {"pt-BR": "description_pt_br", "es-419": "description_es_419"}


@dataclass(frozen=True)
class Column:
    name: str
    description: str


@dataclass(frozen=True)
class Table:
    layer: str
    name: str
    description: str
    columns: list[Column] = field(default_factory=list)

    @property
    def qualified_name(self) -> str:
        return f"{self.layer}.{self.name}"


def describe(node: dict, language: str) -> str:
    """A yml node's description in the language, or in English when it has none."""
    english = " ".join((node.get("description") or "").split())
    if language == "en":
        return english
    meta = (node.get("config") or {}).get("meta") or {}
    return " ".join((meta.get(META_KEYS[language]) or "").split()) or english


@cache
def tables(language: str = "en") -> tuple[Table, ...]:
    """Every gold and silver model in the yml files, in file order."""
    if language not in LANGUAGES:
        raise ValueError(f"Unknown language {language!r}; expected one of {LANGUAGES}")
    found = []
    for layer in LAYERS:
        for path in sorted((MODELS / layer).glob("_*.yml")):
            doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            for model in doc.get("models", []):
                columns = [
                    Column(c["name"], describe(c, language)) for c in model.get("columns", [])
                ]
                found.append(Table(layer, model["name"], describe(model, language), columns))
    return tuple(found)


def find(name: str, language: str = "en") -> Table | None:
    """A table by `layer.table` or by its bare name (unique across gold and silver)."""
    return next((t for t in tables(language) if name in (t.qualified_name, t.name)), None)


def markdown(layer: str, language: str = "en") -> str:
    """The tables of one layer and their columns, as Markdown, for an MCP resource."""
    out = [f"# {layer}", ""]
    for table in tables(language):
        if table.layer != layer:
            continue
        out += [f"## {table.qualified_name}", "", table.description, ""]
        out += [f"- `{c.name}`: {c.description}" for c in table.columns]
        out.append("")
    return "\n".join(out)
