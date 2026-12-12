"""Fetch Lotofacil draw results from the API and persist them as raw JSON files."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import NamedTuple

from lotofacil.api_client import fetch_contest, fetch_latest_contest_number
from lotofacil.settings import settings

FIRST_CONTEST_WITH_MONEY = 429  # before it the source sends valorArrecadado as 0


def _output_path(contest_number: int, data_dir: Path) -> Path:
    return data_dir / f"{contest_number}.json"


def save_contest(contest_number: int, data_dir: Path | None = None) -> Path:
    """Fetch one contest and save it to `data_dir/<contest_number>.json`."""
    data_dir = data_dir or settings.lotofacil_data_dir
    data_dir.mkdir(parents=True, exist_ok=True)

    return _write(fetch_contest(contest_number), contest_number, data_dir)


def _write(payload: dict, contest_number: int, data_dir: Path) -> Path:
    path = _output_path(contest_number, data_dir)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def save_range(
    start: int,
    end: int,
    data_dir: Path | None = None,
    skip_existing: bool = True,
    delay_seconds: float = 0.2,
) -> list[Path]:
    """Fetch every contest number in `[start, end]` (inclusive) and save each as JSON."""
    data_dir = data_dir or settings.lotofacil_data_dir
    saved: list[Path] = []

    for contest_number in range(start, end + 1):
        path = _output_path(contest_number, data_dir)
        if skip_existing and path.exists():
            continue
        saved.append(save_contest(contest_number, data_dir))
        time.sleep(delay_seconds)

    return saved


def save_latest(data_dir: Path | None = None) -> Path:
    """Fetch the most recent contest and save it as JSON."""
    contest_number = fetch_latest_contest_number()
    return save_contest(contest_number, data_dir)


def _next_contest_number(data_dir: Path) -> int:
    existing = [int(p.stem) for p in data_dir.glob("*.json") if p.stem.isdigit()]
    return max(existing) + 1 if existing else 1


class SyncResult(NamedTuple):
    fetched: list[int]  # contest numbers saved, in order
    waiting: int | None  # first contest the API has but has not published in full yet


def is_complete(payload: dict) -> bool:
    """Whether a contest payload is the final one, with the balls, the prizes and the sales.

    Right after a draw the API may already list the contest while the prize split is still being
    worked out. Every contest saved so far has tipoPublicacao 3, five prize tiers, 15 balls and,
    from contest 429 on, the money collected, so anything short of that waits for the next run.
    """
    return (
        payload.get("tipoPublicacao") == 3
        and len(payload.get("listaRateioPremio") or []) == 5
        and len(payload.get("listaDezenas") or []) == 15
        and (
            payload.get("numero", 0) < FIRST_CONTEST_WITH_MONEY
            or (payload.get("valorArrecadado") or 0) > 0
        )
    )


def sync_new_contests(data_dir: Path | None = None, delay_seconds: float = 0.2) -> SyncResult:
    """Fetch every contest after the highest one saved, up to the latest the API publishes.

    Asks the API for its latest contest first, so an API error (down, blocked, timing out) raises
    instead of reading as "no new contests". A contest not yet published in full stops the sync
    before it: it is saved on a later run, never half-filled.
    """
    data_dir = data_dir or settings.lotofacil_data_dir
    data_dir.mkdir(parents=True, exist_ok=True)

    latest = fetch_latest_contest_number()
    fetched: list[int] = []
    for contest_number in range(_next_contest_number(data_dir), latest + 1):
        payload = fetch_contest(contest_number)
        if not is_complete(payload):
            return SyncResult(fetched, contest_number)
        _write(payload, contest_number, data_dir)
        fetched.append(contest_number)
        time.sleep(delay_seconds)

    return SyncResult(fetched, None)
