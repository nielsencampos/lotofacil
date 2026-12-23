"""Thin client for the Caixa Lotofacil public API.

Example endpoint: https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil/3783
Calling the base URL without a contest number returns the most recent draw.
"""

from __future__ import annotations

import httpx

from lotofacil.settings import settings

_TIMEOUT = 30.0


def fetch_contest(contest_number: int | None = None) -> dict:
    """Fetch one contest from the Caixa API.

    Args:
        contest_number: Contest to fetch, from 1. None asks for the most recent draw, which the
            API serves at the base URL.

    Returns:
        The JSON payload as the API sent it, with its Portuguese keys (`numero`, `listaDezenas`...).
        It may be incomplete right after a draw: see `lotofacil.fetch.is_complete`.

    Raises:
        httpx.HTTPStatusError: The API answered with an error status, such as the 403 it gives
            GitHub's hosted runners.
        httpx.RequestError: The API could not be reached or took longer than 30 seconds.
        json.JSONDecodeError: The answer is not JSON.
    """
    url = settings.lotofacil_api_base_url
    if contest_number is not None:
        url = f"{url}/{contest_number}"

    response = httpx.get(url, timeout=_TIMEOUT, follow_redirects=True)
    response.raise_for_status()
    return response.json()


def fetch_latest_contest_number() -> int:
    """Ask the API for the number of the most recent draw.

    Returns:
        The contest number. The API may list it before publishing its results in full.

    Raises:
        httpx.HTTPError: The request failed, as in `fetch_contest`.
    """
    payload = fetch_contest(None)
    return int(payload["numero"])
