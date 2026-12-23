"""Tests for `lotofacil load` and the load step of `lotofacil update`: a folder with no contests
never empties `transient.raw`, and an update with nothing new still loads what is on disk."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pytest
from typer.testing import CliRunner

from lotofacil import fetch, load
from lotofacil.cli import app
from lotofacil.db import build_connection
from lotofacil.settings import settings


@pytest.mark.parametrize("folder", ["empty", "mistyped"])
def test_a_folder_without_contests_fails_before_the_database(monkeypatch, tmp_path, folder):
    (tmp_path / "empty").mkdir()

    def no_database():
        raise AssertionError("the database was touched")

    monkeypatch.setattr(load, "build_connection", no_database)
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


def test_a_failed_load_leaves_the_table_as_it_was(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "lotofacil_build_path", tmp_path / "build" / "test.duckdb")

    def folder(name: str, *numbers: int) -> Path:
        (tmp_path / name).mkdir()
        for i, number in enumerate(numbers):
            (tmp_path / name / f"{i}.json").write_text(json.dumps({"numero": number}))
        return tmp_path / name

    def contests() -> list[tuple]:
        with build_connection() as conn:
            return conn.execute("select contest_number, payload from transient.raw").fetchall()

    load.load_directory(folder("good", 1, 2))
    assert contests() == [(1, '{"numero": 1}'), (2, '{"numero": 2}')]
    with pytest.raises(load.NoContestsError):
        load.load_directory(folder("none"))
    with pytest.raises(duckdb.ConstraintException):
        load.load_directory(folder("twice", 3, 3))
    assert len(contests()) == 2
    load.load_directory(folder("fewer", 5))
    assert [number for number, _ in contests()] == [5]
