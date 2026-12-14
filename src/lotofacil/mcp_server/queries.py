"""Read-only queries for the MCP server.

Every query runs as the read-only role (MCP_ROLE in settings), in a read-only transaction with
a statement timeout, and returns at most MAX_ROWS rows. The role's privileges (gold and silver,
select only) are what make it safe; the checks here only keep the answers small and the errors
readable. Identifiers a caller passes are checked against information_schema and quoted, and
values always go as query parameters.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

import psycopg
from psycopg import sql
from pydantic import BaseModel, Field

from lotofacil.settings import settings

MAX_ROWS = 500
DEFAULT_ROWS = 100
TIMEOUT = "5s"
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


@contextmanager
def reader() -> Iterator[psycopg.Connection]:
    """A connection as the read-only role, every transaction read-only, under the server's
    own statement timeout (not only the role's default, which a session could change), and
    rolled back."""
    try:
        conn = psycopg.connect(settings.mcp_conninfo, autocommit=False)
    except psycopg.Error:
        # No details and no cause: the driver's message names the host and the role, and a
        # malformed setting could echo part of the password into the host's log.
        raise QueryError(
            "Cannot connect to PostgreSQL as the read-only role. Is the database up "
            "(./rebuild.sh) and was `lotofacil init-db` run with this MCP_POSTGRES_PASSWORD?"
        ) from None
    conn.read_only = True
    try:
        conn.execute(sql.SQL("set local statement_timeout = {}").format(sql.Literal(TIMEOUT)))
        yield conn
    finally:
        conn.rollback()
        conn.close()


def jsonable(value: Any) -> Any:
    """A database value as JSON: numbers, text, ISO dates, lists and objects."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, list | tuple):
        return [jsonable(v) for v in value]
    if isinstance(value, Mapping):
        return {str(k): jsonable(v) for k, v in value.items()}
    return value


def check_limit(limit: int) -> int:
    if not 1 <= limit <= MAX_ROWS:
        raise QueryError(f"limit must be between 1 and {MAX_ROWS}, got {limit}")
    return limit


def fetch(query: sql.Composable, params: Mapping[str, Any], limit: int) -> dict[str, Any]:
    """Run a query that ends in `limit %(limit)s`; rows as objects, and whether more exist."""
    check_limit(limit)
    with reader() as conn:
        try:
            cursor = conn.execute(query, {**params, "limit": limit + 1})
        except psycopg.errors.QueryCanceled as error:
            raise QueryError(f"The query took longer than {TIMEOUT}; narrow it down") from error
        except (psycopg.errors.DataError, psycopg.errors.UndefinedFunction) as error:
            # A value of the wrong type for its column (text against a number, and so on).
            raise QueryError(f"Bad value: {error.diag.message_primary}") from error
        columns = [d.name for d in cursor.description or []]
        rows = cursor.fetchall()
    return {
        "rows": [
            {c: jsonable(v) for c, v in zip(columns, row, strict=True)} for row in rows[:limit]
        ],
        "row_count": min(len(rows), limit),
        "truncated": len(rows) > limit,
    }


def columns_of(qualified_name: str) -> list[str]:
    """The columns of a gold or silver table, in order; QueryError when there is no such table."""
    layer, _, table = qualified_name.partition(".")
    if layer not in LAYERS or not table:
        raise QueryError(f"Unknown table {qualified_name!r}: use layer.table, gold or silver")
    query = sql.SQL(
        "select column_name from information_schema.columns"
        " where table_schema = %(layer)s and table_name = %(table)s"
        " order by ordinal_position limit %(limit)s"
    )
    rows = fetch(query, {"layer": layer, "table": table}, MAX_ROWS)["rows"]
    if not rows:
        raise QueryError(f"Unknown table {qualified_name!r}; describe_tables lists them")
    return [r["column_name"] for r in rows]


def read_table(
    qualified_name: str,
    columns: list[str] | None = None,
    filters: list[Filter] | None = None,
    order_by: str | None = None,
    descending: bool = False,
    limit: int = DEFAULT_ROWS,
) -> dict[str, Any]:
    """Rows of one gold or silver table, filtered and ordered by columns checked to exist."""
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
        column = sql.Identifier(f.column)
        if f.value is None and f.op in ("=", "<>"):
            null = "is null" if f.op == "=" else "is not null"
            conditions.append(sql.SQL("{} " + null).format(column))
        else:
            conditions.append(
                sql.SQL("{} " + f.op + " {}").format(column, sql.Placeholder(f"v{i}"))
            )
            params[f"v{i}"] = f.value
    query = sql.SQL("select {} from {}").format(
        sql.SQL(", ").join(map(sql.Identifier, wanted)), sql.Identifier(layer, table)
    )
    if conditions:
        query += sql.SQL(" where ") + sql.SQL(" and ").join(conditions)
    if order_by:
        query += sql.SQL(" order by {} " + ("desc" if descending else "asc")).format(
            sql.Identifier(order_by)
        )
    query += sql.SQL(" limit %(limit)s")
    return fetch(query, params, limit)
