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
    """Path of a contest's JSON file, which may not exist yet."""
    return data_dir / f"{contest_number}.json"


class IncompleteContestError(RuntimeError):
    """The API lists the contest but has not published it in full yet."""


def save_contest(contest_number: int, data_dir: Path | None = None) -> Path:
    """Fetch one contest and save it to `data_dir/<contest_number>.json`.

    Args:
        contest_number: Contest to fetch, from 1.
        data_dir: Folder to save into, created when missing. None uses the one in the settings
            (`data/raw`). A file already there for this contest is replaced.

    Returns:
        The path of the file written.

    Raises:
        IncompleteContestError: The API has not published the contest in full yet (see
            `is_complete`). Nothing is saved.
        httpx.HTTPError: The API could not be reached or answered with an error status.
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
    """Write a payload to its contest's file, all or nothing.

    It goes to a temporary file that is then renamed, so an interrupted write never leaves a
    truncated JSON file behind.

    Args:
        payload: What the API sent. It is only indented, never changed.
        contest_number: Contest the file is named after.
        data_dir: Folder to write into, which must exist.

    Returns:
        The path of the file written.
    """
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
    """Fetch every contest of a range and save each one as JSON.

    Args:
        start: First contest number, inclusive.
        end: Last contest number, inclusive.
        data_dir: Folder to save into. None uses the one in the settings.
        skip_existing: Whether to leave alone the contests that already have a file, without
            asking the API for them.
        delay_seconds: Pause after each request, to go easy on the API.

    Returns:
        The paths of the files written, without the contests skipped.

    Raises:
        IncompleteContestError: A contest is not published in full yet. The range stops there and
            the contests before it stay saved.
        httpx.HTTPError: The API could not be reached or answered with an error status. The
            contests before it stay saved.
    """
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
    """Fetch the most recent contest and save it as JSON.

    Args:
        data_dir: Folder to save into. None uses the one in the settings.

    Returns:
        The path of the file written, replacing the one already there.

    Raises:
        IncompleteContestError: The API lists the contest but not all of its results yet.
        httpx.HTTPError: The API could not be reached or answered with an error status.
    """
    contest_number = fetch_latest_contest_number()
    return save_contest(contest_number, data_dir)


def _next_contest_number(data_dir: Path) -> int:
    """Find the first contest number, from 1, with no file yet.

    It is the one after the last saved, or the first hole left by a manual `lotofacil fetch`, so a
    sync never skips a contest.
    """
    existing = {int(p.stem) for p in data_dir.glob("*.json") if p.stem.isdigit()}
    return next(n for n in range(1, len(existing) + 2) if n not in existing)


class SyncResult(NamedTuple):
    """What `sync_new_contests` did.

    Attributes:
        fetched: Contest numbers saved, in order.
        waiting: First contest the API has but has not published in full yet, where the sync
            stopped. None when there is no such contest.
    """

    fetched: list[int]
    waiting: int | None


def _has_top_tier_winner(payload: dict) -> bool:
    """Whether someone hit all 15 balls: `faixa` 1 of the payload's prize split has a winner."""
    return any(
        tier.get("faixa") == 1 and (tier.get("numeroDeGanhadores") or 0) > 0
        for tier in payload.get("listaRateioPremio") or []
    )


def is_complete(payload: dict) -> bool:
    """Tell whether a contest payload is the final one.

    Right after a draw the API may already list the contest while the prize split is still being
    worked out. Every contest saved so far has tipoPublicacao 3, five prize tiers, 15 balls (both
    sorted and in draw order), the date of the next contest, the winning cities when someone hit
    all 15 and, from contest 429 on, the money collected, so anything short of that waits for the
    next run.

    Args:
        payload: One contest as the API sent it.

    Returns:
        True when the payload has all of the above.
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

    Args:
        data_dir: Folder of the JSON files, created when missing. None uses the one in the
            settings. Contests that already have a file are not fetched again.
        delay_seconds: Pause after each contest saved, to go easy on the API.

    Returns:
        The contests saved and the one the sync stopped at, if any.

    Raises:
        httpx.HTTPError: The API could not be reached or answered with an error status. The
            contests saved before it stay, and the next run continues from there.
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
