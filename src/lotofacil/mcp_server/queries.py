"""Read-only queries for the MCP server.

Every query runs as the read-only role (MCP_ROLE in settings), in a read-only transaction with
a statement timeout, and returns at most MAX_ROWS rows. The role's privileges (gold and silver,
select only) are what make it safe; the checks here only keep the answers small and the errors
readable. Identifiers a caller passes are checked against information_schema and quoted, and
values always go as query parameters.

query_sql runs SQL text the host's model writes, and does not parse it. PostgreSQL itself
holds it to the rules: the text goes into `declare ... cursor for`, which takes one query and
nothing else, sent over the extended protocol, which refuses a second statement; the rows come
from `fetch`, so the cap does not depend on the text; the transaction is read-only and the
timeout is armed before the query starts; and the role can neither call set_config() nor
change temp_file_limit (sql/schema.sql), so the query cannot loosen any of it.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

import psycopg
from psycopg import sql
from psycopg.types.string import TextLoader
from pydantic import BaseModel, Field

from lotofacil.settings import settings

MAX_ROWS = 500
DEFAULT_ROWS = 100
TIMEOUT = "5s"
LAYERS = ("gold", "silver")
# query_sql answers: a longer value is cut, and rows stop once the answer passes the total.
MAX_VALUE_CHARS = 2_000
MAX_ANSWER_CHARS = 200_000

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
    """Open a connection as the read-only role, for one transaction.

    The transaction is read-only and under the server's own statement timeout (not only the role's
    default, which a session could change), and it is never committed: closing the connection
    discards it. An explicit rollback could fail on its own (past temp_file_limit, for one) and hide
    the caller's error.

    Yields:
        The open connection, with the timeout already set.

    Raises:
        QueryError: PostgreSQL cannot be reached or refuses the login. It carries no detail from
            the driver, since the host may log it.
    """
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
        conn.close()


def jsonable(value: Any) -> Any:
    r"""Convert a database value to one that JSON can hold.

    Args:
        value: A value as psycopg returns it, arrays and JSON objects included.

    Returns:
        A number, text, boolean, None, list or object. Decimals become floats, and dates and
        timestamps ISO 8601 text. What JSON has no type for (infinity, NaN, times, ranges, UUIDs)
        becomes text too, with bytes written as PostgreSQL does (`\x` and hexadecimal digits).
    """
    if isinstance(value, Decimal | float):
        return float(value) if math.isfinite(float(value)) else str(Decimal(value))
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, list | tuple):
        return [jsonable(v) for v in value]
    if isinstance(value, Mapping):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, bytes):
        return "\\x" + value.hex()
    return value if isinstance(value, str | int | None) else str(value)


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


def fetch(query: sql.Composable, params: Mapping[str, Any], limit: int) -> dict[str, Any]:
    """Run a query of ours as the read-only role and shape its rows for the host.

    Args:
        query: The query, which must end in `limit %(limit)s`. One row more than `limit` is
            requested, to know whether there are more.
        params: Values of the query's other named parameters.
        limit: Most rows to return, from 1 to MAX_ROWS.

    Returns:
        `rows` (one object per row, by column name), `row_count` (rows returned) and `truncated`
        (whether more rows matched).

    Raises:
        QueryError: The limit is out of range, PostgreSQL cannot be reached, the query passed
            TIMEOUT, or a value has the wrong type for its column.
    """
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
    """Read rows of one gold or silver table.

    Every name is checked to be a column of the table before it goes into the query.

    Args:
        qualified_name: The table as `layer.table`.
        columns: Columns to return, in this order. None or an empty list returns them all.
        filters: Conditions a row must all meet. A null value tests for null with `=` and `<>`
            and matches no row with the other operators.
        order_by: Column to sort by. None leaves the order to PostgreSQL, so a limit then keeps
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


def cut(value: Any) -> tuple[Any, bool]:
    """Shorten a value too long for an answer.

    Args:
        value: A value from `jsonable`.

    Returns:
        The value and False when its JSON text has at most MAX_VALUE_CHARS characters. Otherwise
        that JSON text cut to them, with "..." at the end, and True.
    """
    text = json.dumps(value, ensure_ascii=False)
    if len(text) <= MAX_VALUE_CHARS:
        return value, False
    return text[:MAX_VALUE_CHARS] + "...", True


def query_sql(text: str, limit: int = DEFAULT_ROWS) -> dict[str, Any]:
    """Run one query written by the host's model, as the read-only role.

    The text is not checked here: PostgreSQL holds it to the rules, as the module's docstring
    explains.

    Args:
        text: One `select`, `with`, `values` or `table` query.
        limit: Most rows to return, from 1 to MAX_ROWS.

    Returns:
        `columns` (their names), `rows` (lists in the order of `columns`, since a query may repeat a
        name), `row_count`, `truncated` (whether rows were left out, by `limit` or because the
        answer passed MAX_ANSWER_CHARS) and `values_cut` (whether a value was cut to
        MAX_VALUE_CHARS).

    Raises:
        QueryError: The text is empty, the limit is out of range, PostgreSQL cannot be reached or
            refused the query, or the query passed TIMEOUT or the role's temp_file_limit.
    """
    check_limit(limit)
    if not text.strip():
        raise QueryError("Give a query: select ... from gold.<table>")
    with reader() as conn:
        # An interval as PostgreSQL writes it: as a timedelta, months and years would turn into
        # 30 and 365 days.
        conn.adapters.register_loader("interval", TextLoader)
        try:
            # prepare=True sends it over the extended protocol: PostgreSQL then refuses more
            # than one statement (psycopg sends a query without parameters as a simple query,
            # which runs everything after a `;`).
            conn.execute("declare q no scroll cursor for " + text, prepare=True)
            cursor = conn.execute(sql.SQL("fetch forward {} from q").format(sql.Literal(limit + 1)))
            # Inside the try: a date Python cannot hold (infinity, BC) fails here.
            fetched = cursor.fetchall()
        except psycopg.errors.QueryCanceled as error:
            raise QueryError(f"The query took longer than {TIMEOUT}; narrow it down") from error
        except psycopg.errors.ConfigurationLimitExceeded as error:
            raise QueryError(
                "The query needed more temporary disk than the role may use; narrow it down"
            ) from error
        except psycopg.DatabaseError as error:
            message = error.diag.message_primary or str(error)
            raise QueryError(f"PostgreSQL refused the query: {message}") from error
        columns = [d.name for d in cursor.description or []]
    rows, size, cut_any, truncated = [], 0, False, len(fetched) > limit
    for row in fetched[:limit]:
        values = []
        for value in row:
            value, was_cut = cut(jsonable(value))
            values.append(value)
            cut_any = cut_any or was_cut
        size += len(json.dumps(values, ensure_ascii=False))
        if rows and size > MAX_ANSWER_CHARS:
            truncated = True
            break
        rows.append(values)
    return {
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated,
        "values_cut": cut_any,
    }
