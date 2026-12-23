"""Publish the gold and silver tables as the committed database file.

dbt builds every layer in a work file that git ignores. What the report, the notebooks and the MCP
server read is a second file with only gold and silver, each table sorted by its natural order and
packed, which keeps it small and its history in git light. DuckDB does not write the same bytes
twice, so two files are compared by the content of their tables.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from lotofacil.settings import settings

LAYERS = ("silver", "gold")


def _tables(conn: duckdb.DuckDBPyConnection, database: str) -> dict[str, list[tuple[str, str]]]:
    """Map each gold and silver table (`layer.table`) to its columns' names and types, in order."""
    rows = conn.execute(
        "select schema_name || '.' || table_name, column_name, data_type from duckdb_columns()"
        " where database_name = ? and schema_name in ? order by 1, column_index",
        [database, LAYERS],
    ).fetchall()
    tables: dict[str, list[tuple[str, str]]] = {}
    for table, column, data_type in rows:
        tables.setdefault(table, []).append((column, data_type))
    return tables


def _attach(conn: duckdb.DuckDBPyConnection, path: Path, name: str, options: str = "") -> None:
    """Attach a database file under a name."""
    quoted = str(path).replace("'", "''")
    conn.execute(f"attach '{quoted}' as {name} {options}")


def publish(build: Path | None = None, target: Path | None = None) -> list[str]:
    """Copy the gold and silver tables of the work file to a new, packed file.

    The new file replaces the old one only when it is complete, so a failure leaves the old one.

    Args:
        build: The work file dbt built. None uses the one in the settings.
        target: The file to write. None uses the one in the settings.

    Returns:
        The tables copied, as `layer.table`.

    Raises:
        duckdb.Error: The work file does not exist or is in use.
    """
    build, target = build or settings.lotofacil_build_path, target or settings.lotofacil_db_path
    fresh = target.with_name(target.name + ".new")
    fresh.unlink(missing_ok=True)
    with duckdb.connect() as conn:
        _attach(conn, build, "build", "(read_only)")
        _attach(conn, fresh, "fresh")
        tables = _tables(conn, "build")
        for layer in LAYERS:
            conn.execute(f"create schema fresh.{layer}")
        for table in tables:
            conn.execute(f"create table fresh.{table} as from build.{table} order by all")
        comments = conn.execute(
            "select 'table fresh.' || schema_name || '.' || table_name, comment"
            " from duckdb_tables() where database_name = 'build' and schema_name in $layers"
            " union all"
            " select 'column fresh.' || schema_name || '.' || table_name || '.' || column_name,"
            " comment from duckdb_columns() where database_name = 'build'"
            " and schema_name in $layers",
            {"layers": LAYERS},
        ).fetchall()
        for name, comment in comments:
            if comment is not None:
                conn.execute(f"comment on {name} is '{comment.replace("'", "''")}'")
    fresh.replace(target)
    return list(tables)


def differences(build: Path | None = None, target: Path | None = None) -> list[str]:
    """Compare the gold and silver tables of two files, whatever the order of their rows.

    Args:
        build: One file, such as the work file just built. None uses the one in the settings.
        target: The other, such as the committed file. None uses the one in the settings.

    Returns:
        One line per table that differs, in its columns or in its rows. Empty when they match.

    Raises:
        duckdb.Error: One of the files does not exist or is in use.
    """
    found = []
    with duckdb.connect() as conn:
        _attach(conn, build or settings.lotofacil_build_path, "build", "(read_only)")
        _attach(conn, target or settings.lotofacil_db_path, "target", "(read_only)")
        ours, theirs = _tables(conn, "build"), _tables(conn, "target")
        for table in sorted(ours | theirs):
            if ours.get(table) != theirs.get(table):
                found.append(f"{table}: the columns differ, or one file does not have it")
                continue
            only_ours, only_theirs = (
                conn.execute(
                    f"select count(*) from (from {a}.{table} except all from {b}.{table})"
                ).fetchone()[0]
                for a, b in (("build", "target"), ("target", "build"))
            )
            if only_ours or only_theirs:
                found.append(f"{table}: {only_ours} rows only in build, {only_theirs} in target")
    return found
