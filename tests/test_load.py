"""Tests for `lotofacil load` and the load step of `lotofacil update`: a folder with no contests
never empties `transient.raw`, and an update with nothing new still loads what is on disk."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from lotofacil import fetch, load
from lotofacil.cli import app
from lotofacil.db import get_connection


@pytest.mark.parametrize("folder", ["empty", "mistyped"])
def test_a_folder_without_contests_fails_before_the_database(monkeypatch, tmp_path, folder):
    (tmp_path / "empty").mkdir()

    def no_database():
        raise AssertionError("the database was touched")

    monkeypatch.setattr(load, "init_schema", no_database)
    monkeypatch.setattr(load, "get_connection", no_database)
    result = CliRunner().invoke(app, ["load", "--data-dir", str(tmp_path / folder)])
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)  # a message, not a traceback
    assert "No JSON files in" in result.output and folder in result.output.replace("\n", "")


@pytest.mark.parametrize(("options", "loads"), [([], 1), (["--skip-load"], 0)])
def test_an_update_with_nothing_new_still_loads(monkeypatch, tmp_path, options, loads):
    loaded = []
    monkeypatch.setattr(fetch, "sync_new_contests", lambda data_dir: fetch.SyncResult([], None))
    monkeypatch.setattr(load, "load_directory", lambda data_dir: loaded.append(data_dir) or [1, 2])
    result = CliRunner().invoke(app, ["update", "--data-dir", str(tmp_path), *options])
    assert result.exit_code == 0
    assert "No new contests found" in result.output
    assert loaded == [tmp_path] * loads
    assert ("Loaded 2 contest(s)" in result.output) is bool(loads)


@pytest.mark.database
def test_a_folder_without_contests_leaves_the_table_as_it_was(tmp_path):
    def contests() -> tuple:
        with get_connection() as conn:
            return conn.execute("select count(*), max(fetched_at) from transient.raw").fetchone()

    before = contests()
    assert before[0] > 0
    with pytest.raises(load.NoContestsError):
        load.load_directory(tmp_path)
    assert contests() == before
