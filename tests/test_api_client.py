"""Tests for the Caixa API client: the real httpx code against a fake network."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from lotofacil import api_client
from lotofacil.settings import settings

BASE = "https://caixa.invalid/api/lotofacil"
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"

# Both functions make the same request, so both must treat a bad answer the same way.
each_function = pytest.mark.parametrize(
    "call", [api_client.fetch_contest, api_client.fetch_latest_contest_number]
)


@pytest.fixture(autouse=True)
def base_url(monkeypatch):
    monkeypatch.setattr(settings, "lotofacil_api_base_url", BASE)


def test_a_contest_is_asked_by_number_and_returned_as_sent(http):
    # Contest 2 was drawn in GUARAÇAÍ: its accents must survive the trip.
    body = (RAW / "2.json").read_bytes()
    http.routes[f"{BASE}/2"] = httpx.Response(200, content=body)
    payload = api_client.fetch_contest(2)
    assert payload == json.loads(body)
    assert payload["nomeMunicipioUFSorteio"] == "GUARAÇAÍ, SP"
    assert [(r.method, str(r.url)) for r in http.requests] == [("GET", f"{BASE}/2")]


def test_without_a_number_the_base_url_gives_the_latest_contest(http):
    http.routes[BASE] = httpx.Response(200, json={"numero": 3000})
    assert api_client.fetch_contest() == {"numero": 3000}
    assert http.urls == [BASE]


def test_the_latest_contest_number_is_an_integer(http):
    http.routes[BASE] = httpx.Response(200, json={"numero": "3000"})
    latest = api_client.fetch_latest_contest_number()
    assert latest == 3000 and isinstance(latest, int)
    assert http.urls == [BASE]


@each_function
def test_redirects_are_followed(http, call):
    moved = "https://moved.invalid/lotofacil"
    http.routes[BASE] = httpx.Response(302, headers={"Location": moved})
    http.routes[moved] = httpx.Response(200, json={"numero": 3000})
    assert call() in (3000, {"numero": 3000})
    assert http.urls == [BASE, moved]


@each_function
@pytest.mark.parametrize("status", [403, 404, 500])
def test_an_http_error_raises_even_with_a_json_body(http, call, status):
    http.routes[BASE] = httpx.Response(status, json={"numero": 3000})
    with pytest.raises(httpx.HTTPStatusError) as caught:
        call()
    assert caught.value.response.status_code == status


@each_function
def test_a_timeout_raises(http, call):
    http.routes[BASE] = httpx.ReadTimeout("too slow")
    with pytest.raises(httpx.TimeoutException):
        call()


@each_function
def test_a_body_that_is_not_json_raises(http, call):
    # What a firewall's block page looks like when it comes with status 200.
    http.routes[BASE] = httpx.Response(200, html="<html>Acesso negado</html>")
    with pytest.raises(json.JSONDecodeError):
        call()


@each_function
def test_every_request_has_the_timeout(http, call):
    http.routes[BASE] = httpx.Response(200, json={"numero": 3000})
    call()
    # 30 seconds, not httpx's default of 5.
    timeout = http.requests[0].extensions["timeout"]
    assert timeout == dict.fromkeys(("connect", "read", "write", "pool"), 30.0)
