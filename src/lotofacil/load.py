"""Load raw JSON draw files from disk into the PostgreSQL `transient.raw` table."""

from __future__ import annotations

import json
from pathlib import Path

from lotofacil.db import get_connection, init_schema
from lotofacil.settings import settings


def _strip_null_bytes(value):
    """Recursively remove NUL characters, which PostgreSQL's JSONB type rejects."""
    if isinstance(value, str):
        return value.replace("\x00", "")
    if isinstance(value, dict):
        return {key: _strip_null_bytes(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_strip_null_bytes(item) for item in value]
    return value


_INSERT_SQL = """
    INSERT INTO transient.raw (contest_number, payload)
    VALUES (%(contest_number)s, %(payload)s)
"""


class NoContestsError(RuntimeError):
    """The data directory has no JSON file to load."""


def _row(path: Path) -> dict:
    """The parameters of one JSON file's row in `transient.raw`."""
    payload = _strip_null_bytes(json.loads(path.read_text(encoding="utf-8")))
    return {"contest_number": int(payload["numero"]), "payload": json.dumps(payload)}


def load_directory(data_dir: Path | None = None) -> list[int]:
    """Replace the contents of `transient.raw` with every `*.json` file in `data_dir`.

    One transaction empties the table and inserts every file, so the table always holds
    exactly what `data_dir` holds: a file removed from it does not survive in the database,
    and a failure halfway leaves the previous contents. Returns the contest numbers loaded.

    Raises NoContestsError, and leaves the table as it was, when `data_dir` has no JSON file: a
    mistyped or relative path, not a request to empty the table.
    """
    data_dir = data_dir or settings.lotofacil_data_dir
    rows = [_row(path) for path in sorted(data_dir.glob("*.json"))]
    if not rows:
        raise NoContestsError(f"No JSON files in {data_dir.resolve()}; nothing was loaded")

    init_schema()
    with get_connection() as conn:
        conn.execute("TRUNCATE transient.raw")
        with conn.cursor() as cursor:
            cursor.executemany(_INSERT_SQL, rows)
        conn.commit()

    return [row["contest_number"] for row in rows]
