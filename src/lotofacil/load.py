"""Load raw JSON draw files from disk into the `transient.raw` table."""

from __future__ import annotations

import json
from pathlib import Path

from lotofacil.db import build_connection
from lotofacil.settings import settings


def _strip_null_bytes(value):
    """Remove NUL characters, which DuckDB's JSON functions reject, from a JSON value.

    Args:
        value: Any parsed JSON value. Objects and lists are searched to any depth.

    Returns:
        The same value with NULs removed from its strings. The keys of objects are left as they are.
    """
    if isinstance(value, str):
        return value.replace("\x00", "")
    if isinstance(value, dict):
        return {key: _strip_null_bytes(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_strip_null_bytes(item) for item in value]
    return value


_INSERT_SQL = """
    insert into transient.raw (contest_number, payload)
    select unnest($contest_numbers), unnest($payloads)::json
"""


class NoContestsError(RuntimeError):
    """The data directory has no JSON file to load."""


def _row(path: Path) -> dict:
    """Read one JSON file as a row of `transient.raw`.

    The contest number comes from the payload's `numero`, not from the file's name.
    """
    payload = _strip_null_bytes(json.loads(path.read_text(encoding="utf-8")))
    return {"contest_number": int(payload["numero"]), "payload": json.dumps(payload)}


def load_directory(data_dir: Path | None = None) -> list[int]:
    """Replace the contents of `transient.raw` with every `*.json` file in `data_dir`.

    One transaction empties the table and inserts every file, so the table always holds
    exactly what `data_dir` holds: a file removed from it does not survive in the database,
    and a failure halfway leaves the previous contents. The schema is created first when missing.

    Args:
        data_dir: Folder to read, without its subfolders. None uses the one in the settings.

    Returns:
        The contest numbers loaded, in the order of the file names as text (1, 10, 100...).

    Raises:
        NoContestsError: `data_dir` has no JSON file: a mistyped or relative path, not a request
            to empty the table, which is left as it was.
        json.JSONDecodeError: A file is not valid JSON. The table is left as it was.
        KeyError: A file has no `numero`. The table is left as it was.
        duckdb.Error: The database file is in use, or refuses a row, such as a contest that two
            files hold.
    """
    data_dir = data_dir or settings.lotofacil_data_dir
    rows = [_row(path) for path in sorted(data_dir.glob("*.json"))]
    if not rows:
        raise NoContestsError(f"No JSON files in {data_dir.resolve()}; nothing was loaded")

    with build_connection() as conn:
        conn.begin()
        conn.execute("truncate transient.raw")
        conn.execute(
            _INSERT_SQL,
            {
                "contest_numbers": [row["contest_number"] for row in rows],
                "payloads": [row["payload"] for row in rows],
            },
        )
        conn.commit()

    return [row["contest_number"] for row in rows]
