"""The process that runs one query of query_sql, and dies with it.

`python -m lotofacil.mcp_server.sandbox` reads one request as JSON from stdin and writes one answer
as JSON to stdout. DuckDB's own settings (see `connect`) keep the query read-only and inside the
database file, but they are not enough for its limits: a single function call can sleep past
max_execution_time or allocate past memory_limit. Here the operating system holds them, on Linux:
the address space, the CPU time and the size of any file written. The server kills the process when
its time is up, on every system.
"""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import duckdb

# query_sql answers: a longer value is cut, and rows stop once the answer passes the total.
MAX_VALUE_CHARS = 2_000
MAX_ANSWER_CHARS = 200_000
# Address space, not memory in use: DuckDB reserves much more than it touches.
ADDRESS_SPACE_BYTES = 2 * 1024**3
MEMORY_LIMIT = "512MB"


def connect(path: str, timeout_ms: int) -> duckdb.DuckDBPyConnection:
    """Open the database for queries that nobody reviewed.

    Read-only, with no access to any other file, the network, extensions or Python variables, no
    temporary files, and with its settings locked, so that no query can loosen any of it.

    Args:
        path: The DuckDB file.
        timeout_ms: How long a query may run, in milliseconds. A function call that takes longer
            on its own is not interrupted.

    Returns:
        The open connection.

    Raises:
        duckdb.IOException: The file does not exist.
    """
    return duckdb.connect(
        path,
        read_only=True,
        config={
            "enable_external_access": False,
            "allow_community_extensions": False,
            "autoinstall_known_extensions": False,
            "autoload_known_extensions": False,
            "python_enable_replacements": False,
            "temp_directory": "",
            "memory_limit": MEMORY_LIMIT,
            "threads": 2,
            "max_execution_time": timeout_ms,
            "lock_configuration": True,
        },
    )


def jsonable(value: Any) -> Any:
    r"""Convert a database value to one that JSON can hold.

    Args:
        value: A value as DuckDB returns it, lists and structs included.

    Returns:
        A number, text, boolean, None, list or object. Decimals become floats, and dates and
        timestamps ISO 8601 text. What JSON has no type for (infinity, NaN, times, UUIDs) becomes
        text too, with bytes written as `\x` and hexadecimal digits.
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


def answer(conn: duckdb.DuckDBPyConnection, text: str, limit: int) -> dict[str, Any]:
    """Run one query and shape its rows for the host.

    Args:
        conn: A connection from `connect`.
        text: The query. Anything but a single `select`, `with`, `values` or `table` is refused.
        limit: Most rows to return.

    Returns:
        `columns`, `rows`, `row_count`, `truncated` and `values_cut`, as `queries.query_sql`
        describes them.

    Raises:
        ValueError: The text is not one query.
        duckdb.Error: DuckDB refused the query.
    """
    statements = conn.extract_statements(text)
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise ValueError("give one query only (select, with, values or table)")
    result = conn.sql(statements[0].query)
    columns = result.columns  # before limit(), which renames the repeated ones
    result = result.limit(limit + 1)
    if any("INTERVAL" in str(t) for t in result.types):
        # As text: in Python, the months and years of an interval would turn into days.
        result = result.project(
            ", ".join(
                f"#{i}::varchar" if "INTERVAL" in str(t) else f"#{i}"
                for i, t in enumerate(result.types, 1)
            )
        )
    fetched = result.fetchall()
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


def limit_process(seconds: int) -> None:
    """Have the operating system cap this process, for good: it cannot raise its own limits.

    Does nothing on Windows, which has no such limits. macOS does not enforce the address space.

    Args:
        seconds: CPU time allowed, in seconds, over all threads.
    """
    try:
        import resource
    except ModuleNotFoundError:
        return
    limits = {
        resource.RLIMIT_CPU: seconds,
        resource.RLIMIT_FSIZE: 0,
        resource.RLIMIT_CORE: 0,
    }
    if sys.platform == "linux":
        limits[resource.RLIMIT_AS] = ADDRESS_SPACE_BYTES
    for kind, value in limits.items():
        resource.setrlimit(kind, (value, value))


def main() -> None:
    """Answer the request in stdin: `{"path", "query", "limit", "timeout_ms"}`.

    The answer is what `answer` returns, or `{"error": message}`.
    """
    request = json.load(sys.stdin)
    # Two threads, for as long as the server waits, plus the start.
    limit_process(2 * math.ceil(request["timeout_ms"] / 1000) + 2)
    try:
        with connect(request["path"], request["timeout_ms"]) as conn:
            result = answer(conn, request["query"], request["limit"])
    except duckdb.InterruptException:
        result = {"error": "timeout"}
    except (MemoryError, duckdb.OutOfMemoryException):
        result = {"error": "memory"}
    except (ValueError, OverflowError, duckdb.Error) as error:
        result = {"error": str(error).split("\n\n")[0] or type(error).__name__}
    json.dump(result, sys.stdout)


if __name__ == "__main__":
    main()
