"""DuckDB connections: the published file to read, the work file to write."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import duckdb

from lotofacil.settings import settings

SCHEMA_SQL_PATH = Path(__file__).resolve().parents[2] / "sql" / "schema.sql"


@contextmanager
def get_connection() -> Iterator[duckdb.DuckDBPyConnection]:
    """Open the published database (gold and silver) for reading, for the length of the block.

    Yields:
        An open read-only connection. Many processes can hold one at the same time.

    Raises:
        duckdb.IOException: The file does not exist.
    """
    with duckdb.connect(settings.lotofacil_db_path, read_only=True) as conn:
        yield conn


@contextmanager
def build_connection() -> Iterator[duckdb.DuckDBPyConnection]:
    """Open the work file for writing, creating it, its folder and `transient.raw` when missing.

    Yields:
        An open connection. No other process can open the file meanwhile.

    Raises:
        duckdb.IOException: Another process has the file open.
    """
    settings.lotofacil_build_path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(settings.lotofacil_build_path) as conn:
        conn.execute(SCHEMA_SQL_PATH.read_text(encoding="utf-8"))
        yield conn
