"""Tests for the commands that ask the Caixa API: what they print and their exit codes."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from lotofacil.cli import app
from lotofacil.settings import settings

BASE = "https://caixa.invalid/api/lotofacil"
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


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
