"""Tests for the holidays seed: the real httpx code against a fake BrasilAPI, writing only to a
temporary folder."""

from __future__ import annotations

import json
import resource
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from lotofacil import holidays
from lotofacil.settings import settings

BASE = "https://brasilapi.invalid/feriados"
COMMITTED_SEED = Path(__file__).resolve().parents[1] / "dbt" / "seeds" / "holidays.csv"

YEAR_2018 = [
    {"date": "2018-12-25", "name": "Natal", "type": "national"},
    {"date": "2018-01-01", "name": "Confraternização mundial", "type": "national"},
]
# Easter and Tiradentes fell on the same day.
YEAR_2019 = [
    {"date": "2019-04-21", "name": "Tiradentes", "type": "national"},
    {"date": "2019-04-21", "name": "Páscoa", "type": "national"},
    {"date": "2019-04-21", "name": "Tiradentes", "type": "national"},
]
SEED = (
    "holiday_date,holiday_name\n"
    "2018-01-01,CONFRATERNIZACAO MUNDIAL\n"
    "2018-12-25,NATAL\n"
    "2019-04-21,PASCOA / TIRADENTES\n"
)


@pytest.fixture(autouse=True)
def seed(monkeypatch, tmp_path):
    """The seed path of the settings, moved to a temporary folder; the committed seed must come
    out of every test as it was."""
    committed = COMMITTED_SEED.read_bytes()
    path = tmp_path / "seeds" / "holidays.csv"
    monkeypatch.setattr(settings, "holidays_seed_path", path)
    monkeypatch.setattr(settings, "holidays_api_base_url", BASE)
    yield path
    assert COMMITTED_SEED.read_bytes() == committed


def test_a_year_is_returned_as_sent(http):
    http.routes[f"{BASE}/2018"] = httpx.Response(200, json=YEAR_2018)
    assert holidays.fetch_holidays(2018) == YEAR_2018
    assert [(r.method, str(r.url)) for r in http.requests] == [("GET", f"{BASE}/2018")]
    timeout = http.requests[0].extensions["timeout"]
    assert timeout == dict.fromkeys(("connect", "read", "write", "pool"), 30.0)


def test_redirects_are_followed(http):
    http.routes[f"{BASE}/2018"] = httpx.Response(301, headers={"Location": f"{BASE}/v2/2018"})
    http.routes[f"{BASE}/v2/2018"] = httpx.Response(200, json=YEAR_2018)
    assert holidays.fetch_holidays(2018) == YEAR_2018


def test_the_seed_has_one_sorted_unaccented_row_per_date(http, tmp_path):
    http.routes[f"{BASE}/2018"] = httpx.Response(200, json=YEAR_2018)
    http.routes[f"{BASE}/2019"] = httpx.Response(200, json=YEAR_2019)
    output = tmp_path / "new" / "folder" / "holidays.csv"
    assert holidays.write_seed(2018, 2019, output) == (output, 3)
    assert output.read_bytes() == SEED.encode()
    assert not settings.holidays_seed_path.exists()


def test_by_default_the_seed_covers_2003_to_next_year(http, monkeypatch, seed):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2005, 12, 31, tzinfo=tz or UTC)

    monkeypatch.setattr(holidays, "datetime", Clock)
    years = range(2003, 2007)
    for year in years:
        day = {"date": f"{year}-12-25", "name": "Natal"}
        http.routes[f"{BASE}/{year}"] = httpx.Response(200, json=[day])
    assert holidays.write_seed() == (seed, 4)
    assert http.urls == [f"{BASE}/{year}" for year in years]
    assert seed.read_text().splitlines()[1:] == [f"{year}-12-25,NATAL" for year in years]


@pytest.mark.parametrize("existing", [True, False], ids=["existing seed", "no seed"])
@pytest.mark.parametrize(
    ("answer", "error"),
    [
        (httpx.Response(403, json=YEAR_2019), httpx.HTTPStatusError),
        (httpx.Response(404, json=YEAR_2019), httpx.HTTPStatusError),
        (httpx.Response(500, json=YEAR_2019), httpx.HTTPStatusError),
        (httpx.ReadTimeout("too slow"), httpx.TimeoutException),
        (httpx.Response(200, html="<html></html>"), json.JSONDecodeError),
        (httpx.Response(200, json=[{"date": "2019-04-21"}]), KeyError),
    ],
    ids=["403", "404", "500", "timeout", "not JSON", "no name"],
)
def test_an_error_in_a_later_year_leaves_the_seed_as_it_was(http, seed, answer, error, existing):
    # 2018 answers well: a seed written year by year would already be half replaced.
    http.routes[f"{BASE}/2018"] = httpx.Response(200, json=YEAR_2018)
    http.routes[f"{BASE}/2019"] = answer
    before = b"holiday_date,holiday_name\n2017-12-25,NATAL\n"
    if existing:
        seed.parent.mkdir()
        seed.write_bytes(before)
    with pytest.raises(error):
        holidays.write_seed(2018, 2019)
    assert http.urls == [f"{BASE}/2018", f"{BASE}/2019"]
    files = [p for p in seed.parent.rglob("*") if p.is_file()]
    if existing:
        assert files == [seed] and seed.read_bytes() == before
    else:
        assert files == []


def test_a_write_that_fails_halfway_leaves_the_seed_as_it_was(http, seed):
    http.routes[f"{BASE}/2018"] = httpx.Response(200, json=YEAR_2018)
    before = b"holiday_date,holiday_name\n2017-12-25,NATAL\n"
    seed.parent.mkdir()
    seed.write_bytes(before)
    # The system refuses to write past byte 40, as a full disk would, in the middle of a row.
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(resource.RLIMIT_FSIZE, (40, hard))
    try:
        with pytest.raises(OSError):
            holidays.write_seed(2018, 2018)
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, (soft, hard))
    assert seed.read_bytes() == before
