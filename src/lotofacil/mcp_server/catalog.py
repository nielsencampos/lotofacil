"""Table and column descriptions for the MCP server, read from the dbt yml files.

The yml files hold every description in English, Brazilian Portuguese and Latin American
Spanish (read by lotofacil.dictionary, the same source as docs/DATA_DICTIONARY.md). PostgreSQL
comments only carry the English text, so the server reads the yml to offer all three. A text
missing in the chosen language falls back to English.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cache

from lotofacil import dictionary

LAYERS = ("gold", "silver")
LANGUAGES = dictionary.LANGUAGES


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


def pick(text: dict[str, str], language: str) -> str:
    """The text in the language, on one line, or the English one when it has none."""
    return " ".join(text[language].split()) or " ".join(text["en"].split())


def describe(node: dict, language: str) -> str:
    """A yml node's description in the language, or in English when it has none."""
    return pick(dictionary.texts(node), language)


@cache
def tables(language: str = "en") -> tuple[Table, ...]:
    """Every gold and silver model in the yml files, in file order."""
    if language not in LANGUAGES:
        raise ValueError(f"Unknown language {language!r}; expected one of {LANGUAGES}")
    return tuple(
        Table(
            t.schema,
            t.name,
            pick(t.text, language),
            [Column(name, pick(text, language)) for name, text in t.columns],
        )
        for t in dictionary.read_tables()
        if t.schema in LAYERS and not t.seed
    )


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
