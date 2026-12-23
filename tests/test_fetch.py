"""Tests for the contest sync: API errors raise, incomplete contests wait for a later run."""

from __future__ import annotations

import json

import httpx
import pytest

from lotofacil import fetch


def payload(number: int, **changes: object) -> dict:
    """A contest payload with the fields is_complete looks at, complete unless changed."""
    return {
        "numero": number,
        "tipoPublicacao": 3,
        "listaDezenas": [f"{b:02d}" for b in range(1, 16)],
        "dezenasSorteadasOrdemSorteio": [f"{b:02d}" for b in range(15, 0, -1)],
        "listaRateioPremio": [{"faixa": f, "numeroDeGanhadores": f} for f in range(1, 6)],
        "listaMunicipioUFGanhadores": [{"ganhadores": 1, "municipio": "SAO PAULO", "uf": "SP"}],
        "dataProximoConcurso": "21/12/2026",
        "valorArrecadado": 1000.0,
    } | changes


def saved(data_dir, last: int) -> None:
    """Contests 1 to `last` already saved, as the sync expects: no holes."""
    for number in range(1, last + 1):
        (data_dir / f"{number}.json").write_text("{}")


@pytest.fixture
def api(monkeypatch):
    """A fake API: set `contests` (number -> payload) and `latest`, or `error` to fail."""
    state = {"contests": {}, "latest": 0, "error": None}

    def fetch_contest(number):
        if state["error"]:
            raise state["error"]
        return state["contests"][number]

    def fetch_latest():
        if state["error"]:
            raise state["error"]
        return state["latest"]

    monkeypatch.setattr(fetch, "fetch_contest", fetch_contest)
    monkeypatch.setattr(fetch, "fetch_latest_contest_number", fetch_latest)
    return state


def test_fetches_every_new_contest_up_to_the_latest(api, tmp_path):
    saved(tmp_path, 10)
    api["contests"] = {n: payload(n) for n in (11, 12)}
    api["latest"] = 12
    assert fetch.sync_new_contests(tmp_path, delay_seconds=0) == ([11, 12], None)
    assert json.loads((tmp_path / "12.json").read_text())["numero"] == 12


def test_nothing_new_is_not_an_error(api, tmp_path):
    saved(tmp_path, 12)
    api["latest"] = 12
    assert fetch.sync_new_contests(tmp_path, delay_seconds=0) == ([], None)


def test_an_incomplete_contest_waits(api, tmp_path):
    saved(tmp_path, 10)
    api["contests"] = {11: payload(11), 12: payload(12, listaRateioPremio=[])}
    api["latest"] = 12
    assert fetch.sync_new_contests(tmp_path, delay_seconds=0) == ([11], 12)
    assert not (tmp_path / "12.json").exists()


@pytest.mark.parametrize(
    "changes",
    [
        {"tipoPublicacao": 1},
        {"listaDezenas": []},
        {"dezenasSorteadasOrdemSorteio": None},
        {"dezenasSorteadasOrdemSorteio": ["01"] * 14},
        {"valorArrecadado": 0.0},
        {"listaMunicipioUFGanhadores": []},
        {"listaMunicipioUFGanhadores": None},
        {"dataProximoConcurso": None},
        {"dataProximoConcurso": " "},
    ],
)
def test_incomplete_payloads(changes):
    assert fetch.is_complete(payload(3000))
    assert not fetch.is_complete(payload(3000, **changes))


def test_a_contest_without_a_15_hit_winner_has_no_cities_and_is_complete():
    tiers = [{"faixa": f, "numeroDeGanhadores": f - 1} for f in range(1, 6)]
    assert fetch.is_complete(payload(3000, listaRateioPremio=tiers, listaMunicipioUFGanhadores=[]))


def test_early_contests_have_no_money_and_are_complete():
    assert fetch.is_complete(payload(1, valorArrecadado=0.0))


def test_an_api_error_raises_instead_of_reading_as_no_contests(api, tmp_path):
    request = httpx.Request("GET", "https://example.invalid")
    api["error"] = httpx.HTTPStatusError(
        "503", request=request, response=httpx.Response(503, request=request)
    )
    with pytest.raises(httpx.HTTPStatusError):
        fetch.sync_new_contests(tmp_path, delay_seconds=0)


def test_a_sync_fills_the_hole_a_manual_fetch_left(api, tmp_path):
    for n in (1, 2, 4):
        (tmp_path / f"{n}.json").write_text("{}")
    api["contests"] = {n: payload(n) for n in (3, 5)}
    api["latest"] = 5
    assert fetch.sync_new_contests(tmp_path, delay_seconds=0) == ([3, 5], None)
    assert (tmp_path / "4.json").read_text() == "{}"


def test_a_sync_starts_at_the_first_missing_contest(tmp_path):
    for n in (1, 2, 4):
        (tmp_path / f"{n}.json").write_text("{}")
    assert fetch._next_contest_number(tmp_path) == 3
    (tmp_path / "3.json").write_text("{}")
    assert fetch._next_contest_number(tmp_path) == 5
    assert fetch._next_contest_number(tmp_path / "empty") == 1


def test_a_manual_fetch_does_not_save_an_incomplete_contest(api, tmp_path):
    api["contests"] = {12: payload(12, tipoPublicacao=1)}
    with pytest.raises(fetch.IncompleteContestError):
        fetch.save_contest(12, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_a_manual_fetch_leaves_no_temporary_file(api, tmp_path):
    api["contests"] = {12: payload(12)}
    assert fetch.save_contest(12, tmp_path) == tmp_path / "12.json"
    assert [p.name for p in tmp_path.iterdir()] == ["12.json"]
