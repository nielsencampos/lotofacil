"""Read-only queries for the MCP server.

The database file holds only gold and silver, and every query opens it through `sandbox.connect`:
read-only, cut off from every other file and the network, with a timeout and its settings locked.
Identifiers a caller passes are checked against the catalog and quoted, values always go as query
parameters, and an answer has at most MAX_ROWS rows.

query_sql runs SQL text the host's model writes. DuckDB says whether it is one query, and the text
runs in a process of its own (`sandbox`), which the operating system limits and which is killed
when its time is up: no query can hang the server or take its memory.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any, Literal

import duckdb
from pydantic import BaseModel, Field

from lotofacil.mcp_server import sandbox
from lotofacil.mcp_server.sandbox import jsonable
from lotofacil.settings import settings

MAX_ROWS = 500
DEFAULT_ROWS = 100
TIMEOUT_MS = 5_000
LAYERS = ("gold", "silver")

Scalar = str | int | float | bool | None
Operator = Literal["=", "<>", "<", "<=", ">", ">="]


class Filter(BaseModel):
    """One condition of read_table: `column op value`. A null value with = or <> tests null."""

    column: str = Field(description="Column name, as describe_tables lists it.")
    op: Operator = "="
    value: Scalar = Field(description="Value to compare with; dates as YYYY-MM-DD.")


class QueryError(Exception):
    """A query the caller can fix: unknown table or column, bad limit, timeout."""


NO_DATABASE = "Cannot open the database file. Is it there (LOTOFACIL_DB_PATH, ./rebuild.sh)?"


def too_long() -> QueryError:
    """The error of a query that passed the timeout."""
    return QueryError(f"The query took longer than {TIMEOUT_MS / 1000:g}s; narrow it down")


@contextmanager
def reader() -> Iterator[duckdb.DuckDBPyConnection]:
    """Open the database for reading, with the limits of `sandbox.connect`.

    Yields:
        The open connection.

    Raises:
        QueryError: The file does not exist or cannot be opened. The message has no path, since the
            host may log it.
    """
    try:
        conn = sandbox.connect(str(settings.lotofacil_db_path), TIMEOUT_MS)
    except duckdb.Error:
        raise QueryError(NO_DATABASE) from None
    with conn:
        yield conn


def check_limit(limit: int) -> int:
    """Check a row limit given by the caller.

    Args:
        limit: Number of rows asked for.

    Returns:
        The same limit.

    Raises:
        QueryError: The limit is not between 1 and MAX_ROWS.
    """
    if not 1 <= limit <= MAX_ROWS:
        raise QueryError(f"limit must be between 1 and {MAX_ROWS}, got {limit}")
    return limit


def fetch(query: str, params: Mapping[str, Any], limit: int) -> dict[str, Any]:
    """Run a query of ours and shape its rows for the host.

    Args:
        query: The query, which must end in `limit $limit`. One row more than `limit` is
            requested, to know whether there are more.
        params: Values of the query's other named parameters.
        limit: Most rows to return, from 1 to MAX_ROWS.

    Returns:
        `rows` (one object per row, by column name), `row_count` (rows returned) and `truncated`
        (whether more rows matched).

    Raises:
        QueryError: The limit is out of range, the database cannot be opened, the query
            passed the timeout, or a value has the wrong type for its column.
    """
    check_limit(limit)
    with reader() as conn:
        try:
            cursor = conn.execute(query, {**params, "limit": limit + 1})
        except duckdb.InterruptException as error:
            raise too_long() from error
        except (
            duckdb.BinderException,
            duckdb.ConversionException,
            duckdb.InvalidInputException,
        ) as error:
            # A value of the wrong type for its column (text against a number), or too large.
            raise QueryError(f"Bad value: {str(error).splitlines()[0]}") from error
        columns = [d[0] for d in cursor.description or []]
        rows = cursor.fetchall()
    return {
        "rows": [
            {c: jsonable(v) for c, v in zip(columns, row, strict=True)} for row in rows[:limit]
        ],
        "row_count": min(len(rows), limit),
        "truncated": len(rows) > limit,
    }


def columns_of(qualified_name: str) -> list[str]:
    """List the columns of a gold or silver table.

    Args:
        qualified_name: The table as `layer.table`.

    Returns:
        The column names, in the table's order.

    Raises:
        QueryError: There is no such table in gold or silver, or the query failed (see `fetch`).
    """
    layer, _, table = qualified_name.partition(".")
    if layer not in LAYERS or not table:
        raise QueryError(f"Unknown table {qualified_name!r}: use layer.table, gold or silver")
    query = (
        "select column_name from information_schema.columns"
        " where table_schema = $layer and table_name = $table"
        " order by ordinal_position limit $limit"
    )
    rows = fetch(query, {"layer": layer, "table": table}, MAX_ROWS)["rows"]
    if not rows:
        raise QueryError(f"Unknown table {qualified_name!r}; describe_tables lists them")
    return [r["column_name"] for r in rows]


def quoted(name: str) -> str:
    """Quote an identifier."""
    return '"' + name.replace('"', '""') + '"'


def read_table(
    qualified_name: str,
    columns: list[str] | None = None,
    filters: list[Filter] | None = None,
    order_by: str | None = None,
    descending: bool = False,
    limit: int = DEFAULT_ROWS,
) -> dict[str, Any]:
    """Read rows of one gold or silver table.

    Every name is checked to be a column of the table before it goes into the query.

    Args:
        qualified_name: The table as `layer.table`.
        columns: Columns to return, in this order. None or an empty list returns them all.
        filters: Conditions a row must all meet. A null value tests for null with `=` and `<>`
            and matches no row with the other operators.
        order_by: Column to sort by. None leaves the order to DuckDB, so a limit then keeps
            any of the matching rows.
        descending: Whether to sort from the highest value. Ignored without `order_by`.
        limit: Most rows to return, from 1 to MAX_ROWS.

    Returns:
        `rows`, `row_count` and `truncated`, as in `fetch`.

    Raises:
        QueryError: The table or a column does not exist, or the query failed (see `fetch`).
    """
    check_limit(limit)
    known = columns_of(qualified_name)
    wanted = columns or known
    used = [*wanted, *(f.column for f in filters or []), *([order_by] if order_by else [])]
    unknown = sorted({c for c in used if c not in known})
    if unknown:
        raise QueryError(f"Unknown column(s) in {qualified_name}: {', '.join(unknown)}")

    layer, _, table = qualified_name.partition(".")
    conditions, params = [], {}
    for i, f in enumerate(filters or []):
        if f.value is None and f.op in ("=", "<>"):
            conditions.append(f"{quoted(f.column)} is {'' if f.op == '=' else 'not '}null")
        else:
            conditions.append(f"{quoted(f.column)} {f.op} $v{i}")
            params[f"v{i}"] = f.value
    query = f"select {', '.join(map(quoted, wanted))} from {quoted(layer)}.{quoted(table)}"
    if conditions:
        query += " where " + " and ".join(conditions)
    if order_by:
        query += f" order by {quoted(order_by)} {'desc' if descending else 'asc'}"
    return fetch(query + " limit $limit", params, limit)


def query_sql(text: str, limit: int = DEFAULT_ROWS) -> dict[str, Any]:
    """Run one query written by the host's model, in a process of its own.

    Args:
        text: One `select`, `with`, `values` or `table` query.
        limit: Most rows to return, from 1 to MAX_ROWS.

    Returns:
        `columns` (their names), `rows` (lists in the order of `columns`, since a query may repeat a
        name), `row_count`, `truncated` (whether rows were left out, by `limit` or because the
        answer passed MAX_ANSWER_CHARS) and `values_cut` (whether a value was cut to
        MAX_VALUE_CHARS).

    Raises:
        QueryError: The text is empty or not one query, the limit is out of range, the database
            cannot be opened, DuckDB refused the query, or it passed the timeout or the memory.
    """
    check_limit(limit)
    if not text.strip():
        raise QueryError("Give a query: select ... from gold.<table>")
    if not settings.lotofacil_db_path.is_file():
        raise QueryError(NO_DATABASE)
    request = {
        "path": str(settings.lotofacil_db_path),
        "query": text,
        "limit": limit,
        "timeout_ms": TIMEOUT_MS,
    }
    try:
        # One second more is for the process to start: DuckDB's own timeout answers first.
        done = subprocess.run(
            # -P: Python would otherwise import a duckdb.py lying in the current folder.
            [sys.executable, "-P", "-m", sandbox.__name__],
            check=False,
            input=json.dumps(request),
            capture_output=True,
            encoding="utf-8",
            timeout=TIMEOUT_MS / 1000 + 1,
        )
    except subprocess.TimeoutExpired as error:
        raise too_long() from error
    try:
        result = json.loads(done.stdout)
    except ValueError:
        # Killed by one of its limits, or DuckDB crashed: it left no answer.
        result = {"error": "memory"}
    if "error" not in result:
        return result
    if result["error"] == "timeout":
        raise too_long()
    if result["error"] == "memory":
        raise QueryError("The query needed more memory than it may use; narrow it down")
    raise QueryError(f"DuckDB refused the query: {result['error']}")
