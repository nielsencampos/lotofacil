"""Publishing: the committed file gets gold and silver only, and `--check` sees every difference
in content, but not in the order of the rows."""

from __future__ import annotations

import duckdb
import pytest
from typer.testing import CliRunner

from lotofacil.cli import app
from lotofacil.publish import differences, publish
from lotofacil.settings import settings


@pytest.fixture
def files(monkeypatch, tmp_path):
    build, target = tmp_path / "build.duckdb", tmp_path / "out.duckdb"
    monkeypatch.setattr(settings, "lotofacil_build_path", build)
    monkeypatch.setattr(settings, "lotofacil_db_path", target)
    with duckdb.connect(build) as conn:
        conn.execute("create schema bronze; create schema silver; create schema gold")
        conn.execute("create table bronze.b as select 1 as x")
        conn.execute("create table silver.s as select x, [x] as xs from range(3, 0, -1) t (x)")
        conn.execute("create table gold.g as select 1 as x union all select 1")
        conn.execute("comment on table gold.g is 'it''s a table'")
        conn.execute("comment on column gold.g.x is 'a column'")
    return build, target


def test_publish_copies_gold_and_silver_sorted_with_their_comments(files):
    assert publish() == ["gold.g", "silver.s"]
    with duckdb.connect(files[1], read_only=True) as conn:
        assert conn.execute("select count(*) from duckdb_tables()").fetchone() == (2,)
        assert conn.execute("from silver.s").fetchall() == [(1, [1]), (2, [2]), (3, [3])]
        table = conn.execute("select comment from duckdb_tables() where table_name = 'g'")
        assert table.fetchall() == [("it's a table",)]
        column = conn.execute("select comment from duckdb_columns() where table_name = 'g'")
        assert column.fetchall() == [("a column",)]
    assert differences() == []
    assert CliRunner().invoke(app, ["publish", "--check"]).exit_code == 0


@pytest.mark.parametrize(
    ("change", "table"),
    [
        ("update silver.s set xs = [9] where x = 1", "silver.s"),
        ("insert into gold.g values (1)", "gold.g"),  # a repeated row counts
        ("delete from silver.s where x = 1", "silver.s"),
        ("alter table gold.g add column y int", "gold.g"),
        ("create table gold.extra (x int)", "gold.extra"),
        ("drop table gold.g", "gold.g"),
    ],
)
def test_check_names_the_table_that_differs(files, change, table):
    publish()
    before = files[1].read_bytes()
    with duckdb.connect(files[0]) as conn:
        conn.execute(change)
    result = CliRunner().invoke(app, ["publish", "--check"])
    assert result.exit_code == 1 and f"{table}:" in result.output
    assert files[1].read_bytes() == before
