"""Table and column descriptions for the MCP server, read from the dbt yml files.

The yml files hold every description in English, Brazilian Portuguese and Latin American
Spanish (read by lotofacil.dictionary, the same source as docs/DATA_DICTIONARY.md). Database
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
    """A column as the MCP server describes it.

    Attributes:
        name: Column name in the database.
        description: Its description in the language asked for, on one line.
    """

    name: str
    description: str


@dataclass(frozen=True)
class Table:
    """A gold or silver table as the MCP server describes it.

    Attributes:
        layer: `gold` or `silver`, which is also the schema.
        name: Table name, without the layer.
        description: Its description in the language asked for, on one line.
        columns: The table's columns, in the order of the yml file.
    """

    layer: str
    name: str
    description: str
    columns: list[Column] = field(default_factory=list)

    @property
    def qualified_name(self) -> str:
        """The name to use in a query: `layer.table`."""
        return f"{self.layer}.{self.name}"


def pick(text: dict[str, str], language: str) -> str:
    """Choose a description's text in one language.

    Args:
        text: The descriptions by language, as `lotofacil.dictionary.texts` gives them.
        language: One of `LANGUAGES`.

    Returns:
        The text on one line, in English when the language has none.
    """
    return " ".join(text[language].split()) or " ".join(text["en"].split())


def describe(node: dict, language: str) -> str:
    """Describe a yml node in one language, or in English when it has no text in it.

    Args:
        node: A model or column, as parsed from a dbt yml file.
        language: One of `LANGUAGES`.

    Returns:
        The description on one line, or an empty string when there is none at all.
    """
    return pick(dictionary.texts(node), language)


@cache
def tables(language: str = "en") -> tuple[Table, ...]:
    """List every gold and silver model of the yml files.

    The yml files are read once per language and kept, so a running server does not see later
    changes to them.

    Args:
        language: One of `LANGUAGES`.

    Returns:
        The tables in file order: gold, then silver.

    Raises:
        ValueError: The language is not one of `LANGUAGES`.
    """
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
    """Look a table up by its name.

    Args:
        name: `layer.table`, or the bare table name, which is unique across gold and silver.
        language: Language of the descriptions, one of `LANGUAGES`.

    Returns:
        The table, or None when gold and silver have none with that name.
    """
    return next((t for t in tables(language) if name in (t.qualified_name, t.name)), None)


def markdown(layer: str, language: str = "en") -> str:
    """Write the tables of one layer and their columns as Markdown, for an MCP resource.

    Args:
        layer: `gold` or `silver`. Any other name gives a document with no tables.
        language: Language of the descriptions, one of `LANGUAGES`.

    Returns:
        The document: a heading and the description of each table, with its columns as a list.
    """
    out = [f"# {layer}", ""]
    for table in tables(language):
        if table.layer != layer:
            continue
        out += [f"## {table.qualified_name}", "", table.description, ""]
        out += [f"- `{c.name}`: {c.description}" for c in table.columns]
        out.append("")
    return "\n".join(out)
