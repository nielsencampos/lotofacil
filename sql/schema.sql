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
-- are the first. PostgreSQL lets a role change its own defaults (and its password), so the
-- MCP server does not rely on them: it opens every transaction read-only and sets the
-- timeout itself. `lotofacil init-db` puts them back.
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
-- Unlike the two above, temp_file_limit can only be set by a superuser: the reader cannot
-- change or reset it, even on its own role. It caps the disk a sort or a hash of query_sql can
-- spill to.
ALTER ROLE lotofacil_reader SET temp_file_limit = '256MB';

-- query_sql runs one SELECT that the host's model writes. A SELECT cannot hold a SET, but it
-- can call set_config() (to raise work_mem, say), signal other sessions of its own role and
-- write messages to the WAL, which a read-only transaction does not stop. None of it is needed
-- by anyone but the owner, so take it away from PUBLIC: then no query can change a setting at
-- all. The owner keeps them (a superuser does anyway).
DO $$
DECLARE
    fn regprocedure;
BEGIN
    FOREACH fn IN ARRAY ARRAY[
        'pg_catalog.set_config(text, text, boolean)',
        'pg_catalog.pg_cancel_backend(integer)',
        'pg_catalog.pg_terminate_backend(integer, bigint)',
        'pg_catalog.pg_logical_emit_message(boolean, text, text, boolean)',
        'pg_catalog.pg_logical_emit_message(boolean, text, bytea, boolean)'
    ]::regprocedure[] LOOP
        EXECUTE format('REVOKE EXECUTE ON FUNCTION %s FROM PUBLIC', fn);
        EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO %I', fn, current_user);
    END LOOP;
END
$$;

-- Every role may create temporary tables by default (TEMPORARY is granted to PUBLIC). The
-- reader needs none, and a client that turns the read-only default off could fill the disk
-- with them, so take it away. The owner keeps it.
DO $$
BEGIN
    EXECUTE format('REVOKE TEMPORARY ON DATABASE %I FROM PUBLIC', current_database());
    EXECUTE format('GRANT TEMPORARY ON DATABASE %I TO %I', current_database(), current_user);
END
$$;
COMMENT ON ROLE lotofacil_reader IS
    'Read-only access to gold and silver for the MCP server (lotofacil mcp).';
