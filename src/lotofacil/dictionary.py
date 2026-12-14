"""The table and column descriptions in the dbt yml files, in every language.

Every source, model and seed is described in English (`description`, which `persist_docs` also
writes to PostgreSQL as comments), Brazilian Portuguese (`config.meta.description_pt_br`) and
Latin American Spanish (`config.meta.description_es_419`). The data dictionary
(scripts/data_dictionary.py), the report notebooks (scripts/notebooks.py) and the MCP server
(lotofacil.mcp_server.catalog) all read them through this module.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DBT = ROOT / "dbt"
LANGUAGES = ("en", "pt-BR", "es-419")
# The config.meta key that holds each translation.
META_KEYS = {"pt-BR": "description_pt_br", "es-419": "description_es_419"}


@dataclass
class Table:
    schema: str
    name: str
    seed: bool
    text: dict[str, str]
    columns: list[tuple[str, dict[str, str]]] = field(default_factory=list)


def texts(node: dict) -> dict[str, str]:
    """A yml node's description in every language, empty where it has none."""
    meta = (node.get("config") or {}).get("meta") or {}
    text = {"en": (node.get("description") or "").strip()}
    return text | {lang: (meta.get(key) or "").strip() for lang, key in META_KEYS.items()}


def describe(node: dict, where: str, errors: list[str]) -> dict[str, str]:
    """The descriptions of a yml node in every language, recording any that is missing."""
    text = texts(node)
    labels = {"en": "description"} | {lang: f"config.meta.{k}" for lang, k in META_KEYS.items()}
    for lang, label in labels.items():
        if not text[lang]:
            errors.append(f"{where}: no {label}")
    return text


def read_tables(errors: list[str] | None = None) -> list[Table]:
    """Every source, model and seed in the dbt yml files, in file order (bronze, gold, silver,
    then the seeds). A missing description is added to `errors` when given."""
    errors = [] if errors is None else errors
    tables = []
    for path in sorted(DBT.glob("models/*/_*.yml")) + sorted(DBT.glob("seeds/_*.yml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        rel = path.relative_to(ROOT)
        entries = []
        for source in doc.get("sources", []):
            entries += [(source.get("schema", source["name"]), t, False) for t in source["tables"]]
        entries += [(path.parent.name, m, False) for m in doc.get("models", [])]
        entries += [("bronze", s, True) for s in doc.get("seeds", [])]
        for schema, node, seed in entries:
            where = f"{rel}: {node['name']}"
            table = Table(schema, node["name"], seed, describe(node, where, errors))
            for column in node.get("columns", []):
                text = describe(column, f"{where}.{column['name']}", errors)
                table.columns.append((column["name"], text))
            tables.append(table)
    return tables
