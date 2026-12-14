"""Tests for the MCP server: its metadata keeps the ground rules, the catalog is complete, and
(marked `database`, run after a full build) the read-only role and every tool work."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

import pytest

pytest.importorskip("mcp")

import psycopg
from mcp import Client

from lotofacil.db import get_connection
from lotofacil.mcp_server import catalog, queries
from lotofacil.mcp_server.server import build_server
from lotofacil.settings import settings

# Words that frame a draw as predictable. Tool names, titles, descriptions and parameter
# descriptions are what the host's model reads before it calls anything, so none may use them.
PREDICTIVE = re.compile(
    r"\b(due|overdue|hot|cold|likely|likelihood|predict\w*|forecast\w*|lucky|pick|guess\w*"
    r"|strateg\w*|winning numbers)\b",
    re.IGNORECASE,
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    async with Client(build_server("en"), raise_exceptions=True) as c:
        yield c


def schema_texts(schema: object) -> list[str]:
    """Every title and description inside a JSON schema."""
    if isinstance(schema, dict):
        own = [v for k, v in schema.items() if k in ("title", "description") and isinstance(v, str)]
        return own + [t for v in schema.values() for t in schema_texts(v)]
    if isinstance(schema, list):
        return [t for v in schema for t in schema_texts(v)]
    return []


@pytest.mark.anyio
async def test_tool_metadata_has_no_predictive_wording(client):
    tools = (await client.list_tools()).tools
    assert tools
    for tool in tools:
        texts = [tool.name, tool.title or "", tool.description or ""]
        texts += schema_texts(tool.input_schema)
        for text in texts:
            assert not PREDICTIVE.search(text), f"{tool.name}: {text!r}"


@pytest.mark.anyio
async def test_every_tool_is_read_only(client):
    for tool in (await client.list_tools()).tools:
        assert tool.annotations is not None, tool.name
        assert tool.annotations.read_only_hint is True, tool.name
        assert tool.annotations.open_world_hint is False, tool.name


@pytest.mark.anyio
async def test_resources_serve_the_rules_and_both_layers(client):
    uris = {str(r.uri) for r in (await client.list_resources()).resources}
    assert uris == {"lotofacil://rules", "lotofacil://schema/gold", "lotofacil://schema/silver"}
    gold = (await client.read_resource("lotofacil://schema/gold")).contents[0].text
    assert "## gold.cube_contest" in gold
    assert "silver." not in gold.split("\n", 1)[0]


@pytest.mark.parametrize("language", catalog.LANGUAGES)
def test_catalog_describes_every_gold_and_silver_table(language):
    tables = catalog.tables(language)
    assert {t.layer for t in tables} == {"gold", "silver"}
    assert len(tables) == 15
    for table in tables:
        assert table.description, table.qualified_name
        assert table.columns, table.qualified_name
        for column in table.columns:
            assert column.description, f"{table.qualified_name}.{column.name}"


def test_catalog_languages_differ_and_find_by_bare_name():
    english, portuguese = catalog.find("ball_gap", "en"), catalog.find("gold.ball_gap", "pt-BR")
    spanish = catalog.find("ball_gap", "es-419")
    assert english is not None and portuguese is not None and spanish is not None
    assert english.qualified_name == portuguese.qualified_name == spanish.qualified_name
    assert len({english.description, portuguese.description, spanish.description}) == 3
    assert catalog.find("transient.raw") is None
    with pytest.raises(ValueError):
        catalog.tables("es")


def test_jsonable_turns_database_values_into_json():
    value = {"a": [Decimal("1.50"), date(2026, 12, 14)], "b": (1, None)}
    assert queries.jsonable(value) == {"a": [1.5, "2026-12-14"], "b": [1, None]}


@pytest.mark.parametrize("limit", [0, -1, queries.MAX_ROWS + 1])
def test_limit_out_of_range_is_refused(limit):
    with pytest.raises(queries.QueryError):
        queries.check_limit(limit)


def test_filter_refuses_other_operators():
    with pytest.raises(ValueError):
        queries.Filter(column="ball_nbr", op="; drop table", value=1)


# --- Against the built database (`uv run pytest -m database`, after ./rebuild.sh) ---


@pytest.mark.database
def test_reader_role_cannot_write_or_read_other_schemas():
    with queries.reader() as conn:
        for statement in (
            "select * from transient.raw limit 1",
            "select * from bronze.draws limit 1",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(statement)
            conn.rollback()
    with psycopg.connect(settings.mcp_database_url, autocommit=True) as conn:
        # Even with the read-only default turned off, the role has no write privilege.
        conn.execute("set default_transaction_read_only = off")
        for statement in (
            "create table gold.mcp_test (a int)",
            "delete from gold.cube_contest",
            "drop table gold.ball_gap",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(statement)


@pytest.mark.database
def test_read_table_checks_identifiers_and_caps_rows():
    result = queries.read_table(
        "gold.cube_contest", columns=["contest_nbr"], order_by="contest_nbr", limit=3
    )
    assert [r["contest_nbr"] for r in result["rows"]] == [1, 2, 3]
    assert result["truncated"] is True
    dated = queries.read_table(
        "silver.dim_date",
        columns=["date_dt"],
        filters=[queries.Filter(column="date_dt", op="=", value="2003-09-29")],
    )
    assert dated["rows"] == [{"date_dt": "2003-09-29"}]
    assert dated["truncated"] is False
    for table, columns in (
        ("gold.nope", None),
        ("bronze.draws", None),
        ("transient.raw", None),
        ("gold.cube_contest", ['contest_nbr"; drop table x; --']),
    ):
        with pytest.raises(queries.QueryError):
            queries.read_table(table, columns=columns)


@pytest.mark.database
@pytest.mark.anyio
async def test_tools_answer_from_the_database(client):
    contest = await client.call_tool("get_contest", {"contest_nbr": 1})
    assert contest.structured_content["draw_dt"] == "2003-09-29"
    assert len(contest.structured_content["balls_sorted"]) == 15

    balls = await client.call_tool("ball_stats", {})
    rows = balls.structured_content["balls"]
    assert [r["ball_nbr"] for r in rows] == list(range(1, 26))
    assert {"total_pct", "current_gap_qtty"} <= rows[0].keys()

    quintet = await client.call_tool("quintet_count", {"balls": [5, 4, 3, 2, 1]})
    assert quintet.structured_content["together_qtty"] > 0

    similar = await client.call_tool("similar_contests", {"min_shared": 15})
    assert similar.structured_content["rows"] == []

    missing = await client.call_tool("get_contest", {"contest_nbr": 999_999})
    assert missing.is_error


@pytest.mark.database
@pytest.mark.anyio
async def test_report_tests_match_the_report(client):
    from lotofacil.report.analysis import fairness
    from lotofacil.report.data import read_gold

    expected = fairness(read_gold(get_connection).contests)
    result = (await client.call_tool("report_tests", {})).structured_content
    assert result["tests_count"] == len(expected.tests) == 4
    adjusted = [t["adjusted_p_value"] for t in result["tests"]]
    assert adjusted == pytest.approx([expected.adjusted[k] for k in expected.tests])
