"""Tests for the commands that ask Caixa or BrasilAPI: what they print and their exit codes."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from lotofacil.cli import app
from lotofacil.settings import settings

BASE = "https://caixa.invalid/api/lotofacil"
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


each_failure = pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (httpx.Response(403), "403 Forbidden"),
        (httpx.ConnectError("no route to host"), "no route to host"),
        (httpx.Response(200, html="<html>Acesso negado</html>"), "Expecting value"),
    ],
    ids=["403", "unreachable", "not JSON"],
)


@pytest.fixture(autouse=True)
def data_dir(monkeypatch, tmp_path):
    """The raw folder of the settings, moved to a temporary one."""
    path = tmp_path / "contests"
    monkeypatch.setattr(settings, "lotofacil_data_dir", path)
    monkeypatch.setattr(settings, "lotofacil_api_base_url", BASE)
    return path


@pytest.mark.parametrize("option", [True, False], ids=["--data-dir", "settings"])
def test_a_range_says_the_folder_it_was_saved_to(http, data_dir, tmp_path, option):
    http.routes[f"{BASE}/2"] = httpx.Response(200, content=(RAW / "2.json").read_bytes())
    folder = tmp_path / "other" if option else data_dir
    options = ["--data-dir", str(folder)] if option else []
    result = CliRunner().invoke(app, ["fetch", "--start", "2", "--end", "2", *options])
    assert result.exit_code == 0
    assert result.stdout == f"Saved 1 contest(s) (2-2) to {folder}\n"
    assert [p.name for p in folder.iterdir()] == ["2.json"]


@pytest.mark.parametrize(
    ("args", "url"),
    [
        (["fetch", "--latest"], BASE),
        (["fetch", "--contest", "2"], f"{BASE}/2"),
        (["fetch", "--start", "2", "--end", "3"], f"{BASE}/2"),
        (["update", "--skip-load"], BASE),
    ],
    ids=["latest", "contest", "range", "update"],
)
@each_failure
def test_an_api_error_is_one_line_on_stderr_and_exit_code_1(
    http, data_dir, args, url, answer, reason
):
    http.routes[url] = answer
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert result.stdout == ""
    assert result.stderr.startswith("Caixa API error, nothing was saved after it: ")
    assert reason in result.stderr
    assert result.stderr.count("\n") == 1
    assert list(data_dir.glob("*")) == []


@each_failure
def test_a_brasilapi_error_is_one_line_and_leaves_the_seed(
    http, monkeypatch, tmp_path, answer, reason
):
    monkeypatch.setattr(settings, "holidays_api_base_url", "https://brasilapi.invalid")
    http.routes["https://brasilapi.invalid/2018"] = answer
    seed = tmp_path / "holidays.csv"
    seed.write_text("old")
    args = ["holidays", "--start-year", "2018", "--end-year", "2018", "--output", str(seed)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert result.stdout == ""
    assert result.stderr.startswith("BrasilAPI error, the holidays file was not changed: ")
    assert reason in result.stderr
    assert result.stderr.count("\n") == 1
    assert seed.read_text() == "old"
