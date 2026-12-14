-- Transient landing zone: one row per contest, holding the untouched API payload.
-- dbt's bronze models read from this table.
CREATE SCHEMA IF NOT EXISTS transient;

CREATE TABLE IF NOT EXISTS transient.raw (
    contest_number INTEGER PRIMARY KEY,
    payload JSONB NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE transient.raw IS
    'One row per Lotofacil contest, holding the untouched JSON payload fetched from the Caixa public API.';
COMMENT ON COLUMN transient.raw.contest_number IS 'Lotofacil contest number (primary key).';
COMMENT ON COLUMN transient.raw.payload IS 'Raw JSON response from the API.';
COMMENT ON COLUMN transient.raw.fetched_at IS 'Timestamp when the row was loaded into PostgreSQL.';

-- Read-only role for the MCP server (`lotofacil mcp`). It can log in and read gold and
-- silver, nothing else: the grants are given by dbt after every run (dbt/macros/grants.sql),
-- since dbt recreates the tables. The password comes from MCP_POSTGRES_PASSWORD and is set
-- by `lotofacil init-db`. The defaults below are a second line of defense; the privileges
-- are the first.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'lotofacil_reader') THEN
        CREATE ROLE lotofacil_reader LOGIN CONNECTION LIMIT 10;
    END IF;
END
$$;

ALTER ROLE lotofacil_reader SET default_transaction_read_only = on;
ALTER ROLE lotofacil_reader SET statement_timeout = '5s';
ALTER ROLE lotofacil_reader SET search_path = gold, silver;
COMMENT ON ROLE lotofacil_reader IS
    'Read-only access to gold and silver for the MCP server (lotofacil mcp).';
