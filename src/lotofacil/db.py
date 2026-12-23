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
    """Open a connection as the database owner and close it at the end of the block.

    Nothing is committed here: the caller commits, and closing discards what it did not.

    Yields:
        An open connection to the database in the settings.

    Raises:
        psycopg.OperationalError: PostgreSQL cannot be reached or refuses the login.
    """
    conn = psycopg.connect(settings.database_conninfo)
    try:
        yield conn
    finally:
        conn.close()


def init_schema() -> None:
    """Create the raw schema/table and the MCP server's read-only role if they do not exist yet.

    Runs sql/schema.sql, which is safe to repeat, and commits. The role's password is set from the
    settings on every run, so changing MCP_POSTGRES_PASSWORD only takes `lotofacil init-db`. It is
    hashed here (SCRAM-SHA-256, by libpq) and only the hash goes to the server, so the password
    never appears in a statement the server could log.

    Raises:
        psycopg.Error: PostgreSQL cannot be reached, or the user in the settings is not a
            superuser, which sql/schema.sql needs to cap the role's temporary files.
    """
    ddl = SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    with get_connection() as conn:
        conn.execute(ddl)
        verifier = conn.pgconn.encrypt_password(
            settings.mcp_postgres_password.encode(), MCP_ROLE.encode(), b"scram-sha-256"
        )
        conn.execute(
            sql.SQL("alter role {} password {}").format(
                sql.Identifier(MCP_ROLE), sql.Literal(verifier.decode())
            )
        )
        conn.commit()
