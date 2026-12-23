"""Fetch Lotofacil draw results from the API and persist them as raw JSON files."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import NamedTuple

from lotofacil.api_client import fetch_contest, fetch_latest_contest_number
from lotofacil.settings import settings

FIRST_CONTEST_WITH_MONEY = 429  # before it the source sends valorArrecadado as 0


def _output_path(contest_number: int, data_dir: Path) -> Path:
    return data_dir / f"{contest_number}.json"


class IncompleteContestError(RuntimeError):
    """The API lists the contest but has not published it in full yet."""


def save_contest(contest_number: int, data_dir: Path | None = None) -> Path:
    """Fetch one contest and save it to `data_dir/<contest_number>.json`.

    Raises IncompleteContestError, and saves nothing, when the API has not published the
    contest in full yet (see is_complete).
    """
    data_dir = data_dir or settings.lotofacil_data_dir
    data_dir.mkdir(parents=True, exist_ok=True)

    payload = fetch_contest(contest_number)
    if not is_complete(payload):
        raise IncompleteContestError(
            f"Contest {contest_number} is not published in full yet; nothing was saved for it"
        )
    return _write(payload, contest_number, data_dir)


def _write(payload: dict, contest_number: int, data_dir: Path) -> Path:
    """Write the payload to a temporary file and rename it, so an interrupted write never
    leaves a truncated JSON file behind."""
    path = _output_path(contest_number, data_dir)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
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
    """The first contest number, from 1, with no file yet: after the last one saved, or the
    first hole left by a manual `lotofacil fetch`, so a sync never skips a contest."""
    existing = {int(p.stem) for p in data_dir.glob("*.json") if p.stem.isdigit()}
    return next(n for n in range(1, len(existing) + 2) if n not in existing)


class SyncResult(NamedTuple):
    fetched: list[int]  # contest numbers saved, in order
    waiting: int | None  # first contest the API has but has not published in full yet


def _has_top_tier_winner(payload: dict) -> bool:
    return any(
        tier.get("faixa") == 1 and (tier.get("numeroDeGanhadores") or 0) > 0
        for tier in payload.get("listaRateioPremio") or []
    )


def is_complete(payload: dict) -> bool:
    """Whether a contest payload is the final one, with the balls, the prizes, the winning cities,
    the sales and the date of the next draw.

    Right after a draw the API may already list the contest while the prize split is still being
    worked out. Every contest saved so far has tipoPublicacao 3, five prize tiers, 15 balls (both
    sorted and in draw order), the date of the next contest, the winning cities when someone hit
    all 15 and, from contest 429 on, the money collected, so anything short of that waits for the
    next run.
    """
    return (
        payload.get("tipoPublicacao") == 3
        and len(payload.get("listaRateioPremio") or []) == 5
        and len(payload.get("listaDezenas") or []) == 15
        # The same balls in the order they came out: bronze.ball_draws reads this list.
        and len(payload.get("dezenasSorteadasOrdemSorteio") or []) == 15
        and bool((payload.get("dataProximoConcurso") or "").strip())
        and (bool(payload.get("listaMunicipioUFGanhadores")) or not _has_top_tier_winner(payload))
        and (
            payload.get("numero", 0) < FIRST_CONTEST_WITH_MONEY
            or (payload.get("valorArrecadado") or 0) > 0
        )
    )


def sync_new_contests(data_dir: Path | None = None, delay_seconds: float = 0.2) -> SyncResult:
    """Fetch every contest from the first one missing, up to the latest the API publishes.

    Asks the API for its latest contest first, so an API error (down, blocked, timing out) raises
    instead of reading as "no new contests". A contest not yet published in full stops the sync
    before it: it is saved on a later run, never half-filled.
    """
    data_dir = data_dir or settings.lotofacil_data_dir
    data_dir.mkdir(parents=True, exist_ok=True)

    latest = fetch_latest_contest_number()
    fetched: list[int] = []
    for contest_number in range(_next_contest_number(data_dir), latest + 1):
        if _output_path(contest_number, data_dir).exists():
            continue
        payload = fetch_contest(contest_number)
        if not is_complete(payload):
            return SyncResult(fetched, contest_number)
        _write(payload, contest_number, data_dir)
        fetched.append(contest_number)
        time.sleep(delay_seconds)

    return SyncResult(fetched, None)
