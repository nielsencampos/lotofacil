"""Connection settings and `lotofacil init-db`: passwords are quoted in connection strings and
the read-only role's password never travels to the server in plain text."""

from __future__ import annotations

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict

from lotofacil import db
from lotofacil.settings import MCP_ROLE, Settings, settings

AWKWARD = "a b'c@d/e?f=g\\h"


def test_conninfo_quotes_every_password():
    config = Settings(postgres_password=AWKWARD, mcp_postgres_password=AWKWARD)
    owner = conninfo_to_dict(config.database_conninfo)
    reader = conninfo_to_dict(config.mcp_conninfo)
    assert owner["password"] == reader["password"] == AWKWARD
    assert owner["user"] == config.postgres_user
    assert reader["user"] == MCP_ROLE


@pytest.mark.database
def test_init_db_sends_only_a_hash_of_the_reader_password(monkeypatch):
    sent = []
    execute = psycopg.Connection.execute

    def spy(self, query, *args, **kwargs):
        sent.append(query.as_string(self) if hasattr(query, "as_string") else str(query))
        return execute(self, query, *args, **kwargs)

    monkeypatch.setattr(settings, "mcp_postgres_password", AWKWARD)
    monkeypatch.setattr(psycopg.Connection, "execute", spy)
    try:
        db.init_schema()
        monkeypatch.undo()
        assert any(s.lower().startswith("alter role") for s in sent)
        assert not any(AWKWARD in statement for statement in sent)
        with db.get_connection() as conn:
            stored = conn.execute(
                "select rolpassword from pg_authid where rolname = %s", (MCP_ROLE,)
            ).fetchone()
        assert stored[0].startswith("SCRAM-SHA-256$")
        # The server checks the plain-text password against the stored hash.
        with psycopg.connect(Settings(mcp_postgres_password=AWKWARD).mcp_conninfo) as conn:
            assert conn.execute("select current_user").fetchone() == (MCP_ROLE,)
    finally:
        monkeypatch.undo()
        db.init_schema()  # back to the password in the settings
