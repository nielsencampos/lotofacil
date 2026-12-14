"""PostgreSQL connection helpers."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg import sql

from lotofacil.settings import MCP_ROLE, settings

SCHEMA_SQL_PATH = Path(__file__).resolve().parents[2] / "sql" / "schema.sql"


@contextmanager
def get_connection() -> Iterator[psycopg.Connection]:
    conn = psycopg.connect(settings.database_url)
    try:
        yield conn
    finally:
        conn.close()


def init_schema() -> None:
    """Create the raw schema/table and the MCP server's read-only role if they do not exist yet.

    The role's password is set from the settings on every run, so changing
    MCP_POSTGRES_PASSWORD only takes `lotofacil init-db`.
    """
    ddl = SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    with get_connection() as conn:
        conn.execute(ddl)
        conn.execute(
            sql.SQL("alter role {} password {}").format(
                sql.Identifier(MCP_ROLE),
                sql.Literal(settings.mcp_postgres_password),
            )
        )
        conn.commit()
