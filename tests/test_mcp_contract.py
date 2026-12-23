"""The contract an MCP host sees, only through the MCP client: which tools, prompts and
resources exist, and what they answer.

Nothing here names the database behind the server, so this file must keep passing unchanged when
that database changes. Expected answers come from data/raw/, never from what the server says
today, and new contests must not break them: they are either about old contests or counted up to
the latest contest the server has.

The tests marked `database` need the built database (./rebuild.sh).
"""

from __future__ import annotations

import json
import os
from collections import Counter
from functools import cache
from itertools import pairwise
from pathlib import Path

import pytest

if os.environ.get("CI"):
    import mcp  # noqa: F401  (CI installs the extra: fail loudly if it is gone)
else:
    pytest.importorskip("mcp", reason="the mcp extra is not installed: uv sync --extra mcp")

from mcp import Client

from lotofacil.mcp_server.server import build_server

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
BALLS = range(1, 26)
MAX_ROWS = 500

REQUIRED = "required"
FILTER = {
    "column": ("string", REQUIRED),
    "op": ("'=' | '<>' | '<' | '<=' | '>' | '>='", "="),
    "value": ("string | integer | number | boolean | null", REQUIRED),
}
# Every tool, and each parameter's type and default (or REQUIRED).
TOOLS = {
    "describe_tables": {
        "layer": ("'gold' | 'silver' | null", None),
        "table": ("string | null", None),
    },
    "read_table": {
        "table": ("string", REQUIRED),
        "columns": ("array of string | null", None),
        "filters": (f"array of {FILTER} | null", None),
        "order_by": ("string | null", None),
        "descending": ("boolean", False),
        "limit": ("integer", 100),
    },
    "get_contest": {"contest_nbr": ("integer", REQUIRED)},
    "ball_stats": {"ball_nbr": ("integer | null", None)},
    "similar_contests": {
        "contest_nbr": ("integer | null", None),
        "min_shared": ("integer", 14),
        "limit": ("integer", 100),
    },
    "quintet_count": {"balls": ("array of integer", REQUIRED)},
    "query_sql": {"query": ("string", REQUIRED), "limit": ("integer", 100)},
    "report_tests": {},
}
# Every prompt, and whether each argument is required.
PROMPTS = {
    "describe_contest": {"contest_nbr": True},
    "explain_report_section": {"section": True},
    "sales_vs_prize": {"from_contest": False, "to_contest": False},
    "check_a_claim": {"claim": True},
}
RESOURCES = {"lotofacil://rules", "lotofacil://schema/gold", "lotofacil://schema/silver"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    async with Client(build_server("en")) as c:
        yield c


async def answer(client, tool: str, **arguments):
    """A tool's structured answer, which must also be there as JSON text for older hosts."""
    result = await client.call_tool(tool, arguments)
    assert not result.is_error, result.content[0].text
    assert json.loads(result.content[0].text) == result.structured_content
    return result.structured_content


async def refusal(client, tool: str, **arguments) -> str:
    """The error a tool gives. A crash inside a tool reaches the host as the bare prefix, with no
    reason, so a readable error is one that says something after it."""
    result = await client.call_tool(tool, arguments)
    assert result.is_error, result.structured_content
    prefix, text = f"Error executing tool {tool}", result.content[0].text
    assert len(text.removeprefix(prefix).strip(" :")) > 10, text
    assert "Traceback" not in text
    return text


# --- Without a database ---


def parameters(schema: dict, defs: dict) -> dict[str, tuple[str, object]]:
    """The properties of an object schema, in the notation of TOOLS."""
    required = schema.get("required", [])
    return {
        name: (type_of(p, defs), REQUIRED if name in required else p["default"])
        for name, p in schema["properties"].items()
    }


def type_of(schema: dict, defs: dict) -> str:
    if "$ref" in schema:
        return type_of(defs[schema["$ref"].rsplit("/", 1)[1]], defs)
    if "anyOf" in schema:
        return " | ".join(type_of(s, defs) for s in schema["anyOf"])
    if "enum" in schema:
        return " | ".join(map(repr, schema["enum"]))
    if schema["type"] == "array":
        return f"array of {type_of(schema['items'], defs)}"
    if schema["type"] == "object":
        return str(parameters(schema, defs))
    return schema["type"]


@pytest.mark.anyio
async def test_the_tools_and_their_parameters(client):
    tools = {t.name: t.input_schema for t in (await client.list_tools()).tools}
    assert {n: parameters(s, s.get("$defs", {})) for n, s in tools.items()} == TOOLS


@pytest.mark.anyio
async def test_the_prompts_and_their_arguments(client):
    prompts = (await client.list_prompts()).prompts
    found = {p.name: {a.name: bool(a.required) for a in p.arguments or []} for p in prompts}
    assert found == PROMPTS


@pytest.mark.anyio
async def test_the_resources(client):
    resources = (await client.list_resources()).resources
    assert {str(r.uri) for r in resources} == RESOURCES
    for uri in RESOURCES:
        (content,) = (await client.read_resource(uri)).contents
        assert content.mime_type == "text/markdown"
        assert content.text.startswith("# ")
    assert (await client.list_resource_templates()).resource_templates == []


@pytest.mark.anyio
async def test_describe_tables_answers_with_names_and_descriptions(client):
    tables = (await answer(client, "describe_tables"))["tables"]
    assert tables and all(t.keys() == {"table", "description"} for t in tables)
    assert {t["table"].split(".")[0] for t in tables} == {"gold", "silver"}
    one = await answer(client, "describe_tables", table="gold.cube_contest")
    assert one.keys() == {"table", "description", "columns"}
    assert one["columns"][0].keys() == {"name", "description"}
    assert "gold.nope" in await refusal(client, "describe_tables", table="gold.nope")


# --- Against the built database (`uv run pytest -m database`, after ./rebuild.sh) ---


@cache
def raw(contest_nbr: int) -> dict:
    return json.loads((RAW / f"{contest_nbr}.json").read_text(encoding="utf-8"))


@cache
def balls(contest_nbr: int) -> frozenset[int]:
    return frozenset(map(int, raw(contest_nbr)["listaDezenas"]))


def iso(date: str) -> str:
    """29/09/2003 -> 2003-09-29"""
    return "-".join(reversed(date.split("/")))


async def latest_contest(client) -> int:
    """The latest contest the server has, which may be behind data/raw/ on a laptop."""
    found = await answer(
        client,
        "read_table",
        table="gold.cube_contest",
        columns=["contest_nbr"],
        order_by="contest_nbr",
        descending=True,
        limit=1,
    )
    return found["rows"][0]["contest_nbr"]


# The place is normalized (upper case, no accents), so it is written here by hand: GUARAÇAÍ
# and FERNANDÓPOLIS in the source. Contests 34 and 449 have no 15-hit winner; money starts at 429.
@pytest.mark.database
@pytest.mark.anyio
@pytest.mark.parametrize(
    ("contest_nbr", "city", "state"),
    [
        (1, "CRUZ ALTA", "RS"),
        (2, "GUARACAI", "SP"),
        (34, "FERNANDOPOLIS", "SP"),
        (449, "ROLIM DE MOURA", "RO"),
        (1000, "OSASCO", "SP"),
    ],
)
async def test_get_contest_gives_what_the_source_sent(client, contest_nbr, city, state):
    source = raw(contest_nbr)
    contest = await answer(client, "get_contest", contest_nbr=contest_nbr)
    expected = {
        "contest_nbr": contest_nbr,
        "draw_dt": iso(source["dataApuracao"]),
        "next_draw_dt": iso(source["dataProximoConcurso"]),
        "city_nm": city,
        "state_cd": state,
        "is_accumulated_flg": source["acumulado"],
        "balls_draw_order": [int(b) for b in source["dezenasSorteadasOrdemSorteio"]],
        "balls_sorted": [int(b) for b in source["listaDezenas"]],
        "collected_amt": source["valorArrecadado"],
        "next_estimated_prize_amt": source["valorEstimadoProximoConcurso"],
    }
    for tier in source["listaRateioPremio"]:
        hits = 16 - tier["faixa"]
        expected[f"tier_{hits}_winner_qtty"] = tier["numeroDeGanhadores"]
        expected[f"tier_{hits}_prize_amt"] = tier["valorPremio"]
    assert {k: contest[k] for k in expected} == expected
    places = [(p["state_cd"], p["winner_qtty"]) for p in contest["tier_15_winning_locations"]]
    sent = [(p["uf"], p["ganhadores"]) for p in source["listaMunicipioUFGanhadores"]]
    assert sorted(places) == sorted(sent)


@pytest.mark.database
@pytest.mark.anyio
async def test_get_contest_says_which_contest_is_missing(client):
    assert "999999" in await refusal(client, "get_contest", contest_nbr=999_999)


@pytest.mark.database
@pytest.mark.anyio
async def test_ball_stats_counts_every_contest(client):
    latest = await latest_contest(client)
    result = await answer(client, "ball_stats")
    assert result.keys() == {"balls", "note"}
    assert [row["ball_nbr"] for row in result["balls"]] == list(BALLS)
    for row in result["balls"]:
        ball = row["ball_nbr"]
        drawn = [n for n in range(1, latest + 1) if ball in balls(n)]
        gaps = [b - a - 1 for a, b in pairwise(drawn)]
        in_last_10 = sum(n > latest - 10 for n in drawn)
        assert row["total_pct"] == pytest.approx(100 * len(drawn) / (15 * latest), abs=1e-4)
        assert row["last_10_contests_pct"] == pytest.approx(100 * in_last_10 / 150, abs=1e-4)
        assert row["last_contest_nbr"] == drawn[-1]
        assert row["last_draw_dt"] == iso(raw(drawn[-1])["dataApuracao"])
        assert row["current_gap_qtty"] == latest - drawn[-1]
        assert row["max_gap_qtty"] == max(gaps)
        assert row["avg_gap_avg"] == pytest.approx(sum(gaps) / len(gaps), abs=0.01)
    one = await answer(client, "ball_stats", ball_nbr=7)
    assert one["balls"] == [result["balls"][6]]


# Contest 1 is always the earlier of a pair; contest 1000 has pairs on both sides.
@pytest.mark.database
@pytest.mark.anyio
@pytest.mark.parametrize("contest_nbr", [1, 1000])
async def test_similar_contests_finds_every_pair_latest_first(client, contest_nbr):
    latest = await latest_contest(client)
    mine = balls(contest_nbr)
    expected = {
        (min(n, contest_nbr), max(n, contest_nbr)): sorted(mine & balls(n))
        for n in range(1, latest + 1)
        if n != contest_nbr and len(mine & balls(n)) >= 13
    }
    arguments = {"contest_nbr": contest_nbr, "min_shared": 13}
    result = await answer(client, "similar_contests", **arguments, limit=MAX_ROWS)
    assert result.keys() == {"rows", "row_count", "truncated"}
    pairs = [(r["contest_a_nbr"], r["contest_b_nbr"]) for r in result["rows"]]
    assert pairs == sorted(expected, key=lambda pair: pair[::-1], reverse=True)
    for pair, row in zip(pairs, result["rows"], strict=True):
        assert row["shared_balls"] == expected[pair]
        assert row["shared_ball_qtty"] == len(expected[pair])
        assert row["contest_a_draw_dt"] == iso(raw(pair[0])["dataApuracao"])
    assert result["row_count"] == len(expected) and result["truncated"] is False
    few = await answer(client, "similar_contests", **arguments, limit=2)
    assert few == {"rows": result["rows"][:2], "row_count": 2, "truncated": True}


@pytest.mark.database
@pytest.mark.anyio
async def test_similar_contests_of_every_contest_latest_first(client):
    result = await answer(client, "similar_contests", limit=20)
    assert result["row_count"] == len(result["rows"]) == 20 and result["truncated"] is True
    later = [row["contest_b_nbr"] for row in result["rows"]]
    assert later == sorted(later, reverse=True)
    for row in result["rows"]:
        shared = balls(row["contest_a_nbr"]) & balls(row["contest_b_nbr"])
        assert row["shared_balls"] == sorted(shared) and len(shared) >= 14


@pytest.mark.database
@pytest.mark.anyio
async def test_quintet_count_counts_every_contest(client):
    latest = await latest_contest(client)
    result = await answer(client, "quintet_count", balls=[25, 7, 13, 1, 20])
    together = sum({1, 7, 13, 20, 25} <= balls(n) for n in range(1, latest + 1))
    assert [result.pop(f"ball_{i}_nbr") for i in range(1, 6)] == [1, 7, 13, 20, 25]
    assert result.pop("note")
    assert result == {
        "together_qtty": together,
        "together_pct": pytest.approx(100 * together / latest, abs=1e-4),
    }


@pytest.mark.database
@pytest.mark.anyio
async def test_report_tests_gives_four_corrected_tests(client):
    latest = await latest_contest(client)
    result = await answer(client, "report_tests")
    tests = result.pop("tests")
    assert result.pop("note") and result.pop("report").startswith("https://")
    assert result == {
        "contests": latest,
        "last_contest_nbr": latest,
        "tests_count": 4,
        "correction": "Holm",
        "significance": 0.05,
    }
    names = ["Ball frequency", "Odd and even", "Sum of the balls", "Runs"]
    assert [t["test"] for t in tests] == names
    for test in tests:
        assert test.keys() == {
            "test",
            "checks",
            "statistic",
            "degrees_of_freedom",
            "p_value",
            "adjusted_p_value",
        }
        assert 0 <= test["p_value"] <= test["adjusted_p_value"] <= 1
    # The ball frequency test is a chi-square over 25 counts, with a factor for drawing 15 balls
    # without replacement: each ball's variance in one draw is 0.6 * 0.4, not 0.6.
    drawn = Counter(ball for n in range(1, latest + 1) for ball in balls(n))
    expected = latest * 0.6
    chi_square = sum((drawn[b] - expected) ** 2 for b in BALLS) / expected / 0.4 * 24 / 25
    assert tests[0]["degrees_of_freedom"] == 24
    assert tests[0]["statistic"] == pytest.approx(chi_square)


@pytest.mark.database
@pytest.mark.anyio
async def test_every_described_table_is_readable_with_the_described_columns(client):
    for table in (await answer(client, "describe_tables"))["tables"]:
        name = table["table"]
        described = (await answer(client, "describe_tables", table=name))["columns"]
        result = await answer(client, "read_table", table=name, limit=1)
        assert result.keys() == {"rows", "row_count", "truncated"}, name
        assert result["row_count"] == 1, name
        assert set(result["rows"][0]) == {c["name"] for c in described}, name


@pytest.mark.database
@pytest.mark.anyio
@pytest.mark.parametrize(
    ("op", "value", "expected"),
    [
        ("=", 3, [3]),
        ("<>", 3, [n for n in BALLS if n != 3]),
        ("<", 3, [1, 2]),
        ("<=", 3, [1, 2, 3]),
        (">", 23, [24, 25]),
        (">=", 23, [23, 24, 25]),
        ("=", None, []),
        ("<>", None, list(BALLS)),
    ],
)
async def test_read_table_filters(client, op, value, expected):
    result = await answer(
        client,
        "read_table",
        table="silver.dim_ball",
        columns=["ball_nbr"],
        filters=[{"column": "ball_nbr", "op": op, "value": value}],
        order_by="ball_nbr",
    )
    assert result == {
        "rows": [{"ball_nbr": n} for n in expected],
        "row_count": len(expected),
        "truncated": False,
    }


@pytest.mark.database
@pytest.mark.anyio
async def test_read_table_combines_filters_and_compares_dates(client):
    result = await answer(
        client,
        "read_table",
        table="gold.cube_contest",
        columns=["contest_nbr", "draw_dt"],
        filters=[
            {"column": "draw_dt", "op": ">", "value": iso(raw(1)["dataApuracao"])},
            {"column": "draw_dt", "op": "<=", "value": iso(raw(4)["dataApuracao"])},
        ],
        order_by="contest_nbr",
        descending=True,
        limit=2,
    )
    rows = [{"contest_nbr": n, "draw_dt": iso(raw(n)["dataApuracao"])} for n in (4, 3)]
    assert result == {"rows": rows, "row_count": 2, "truncated": True}


@pytest.mark.database
@pytest.mark.anyio
async def test_query_sql_answers_null_dates_decimals_and_arrays(client):
    result = await answer(
        client,
        "query_sql",
        query="select null as nothing, date '2003-09-29' as day,"
        " cast(1234567.89 as decimal(12, 2)) as money, array[3, 1, 2] as balls,"
        " array[1, null] as holes, true as flag, 'São Paulo' as city, 'it''s; 100%' as marks",
    )
    assert result == {
        "columns": ["nothing", "day", "money", "balls", "holes", "flag", "city", "marks"],
        "rows": [
            [None, "2003-09-29", 1234567.89, [3, 1, 2], [1, None], True, "São Paulo", "it's; 100%"]
        ],
        "row_count": 1,
        "truncated": False,
        "values_cut": False,
    }


@pytest.mark.database
@pytest.mark.anyio
async def test_query_sql_reads_the_tables(client):
    result = await answer(
        client,
        "query_sql",
        query="select contest_nbr, draw_dt, balls_sorted, tier_15_prize_amt, collected_amt"
        " from gold.cube_contest where contest_nbr in (1, 1000) order by contest_nbr",
    )
    assert result["rows"] == [
        [
            n,
            iso(raw(n)["dataApuracao"]),
            sorted(balls(n)),
            raw(n)["listaRateioPremio"][0]["valorPremio"],
            raw(n)["valorArrecadado"],
        ]
        for n in (1, 1000)
    ]


@pytest.mark.database
@pytest.mark.anyio
async def test_query_sql_caps_the_rows(client):
    pairs = "select a.ball_nbr from silver.dim_ball as a cross join silver.dim_ball as b"
    for arguments, count in (({}, 100), ({"limit": 1}, 1), ({"limit": MAX_ROWS}, MAX_ROWS)):
        result = await answer(client, "query_sql", query=pairs, **arguments)
        assert len(result["rows"]) == result["row_count"] == count
        assert result["truncated"] is True
    # Exactly as many rows as the limit: nothing was left out.
    every = "select ball_nbr from silver.dim_ball order by ball_nbr"
    result = await answer(client, "query_sql", query=every, limit=25)
    assert result["rows"] == [[n] for n in BALLS] and result["truncated"] is False
    for limit in (0, MAX_ROWS + 1):
        assert str(MAX_ROWS) in await refusal(client, "query_sql", query=every, limit=limit)


@pytest.mark.database
@pytest.mark.anyio
async def test_query_sql_cuts_a_long_value_and_says_so(client):
    result = await answer(client, "query_sql", query="select repeat('x', 100000) as x")
    assert result["values_cut"] is True
    assert 0 < len(result["rows"][0][0]) < 100_000


@pytest.mark.database
@pytest.mark.anyio
async def test_unknown_names_are_named_in_the_error(client):
    assert "nope" in await refusal(client, "query_sql", query="select * from gold.nope")
    assert "nope" in await refusal(client, "query_sql", query="select nope from gold.ball_gap")
    assert "gold.nope" in await refusal(client, "read_table", table="gold.nope")
    assert "nope" in await refusal(client, "read_table", table="gold.ball_gap", columns=["nope"])


# The writes would change nothing if one ever got through: no row matches, no table is there.
@pytest.mark.database
@pytest.mark.anyio
@pytest.mark.parametrize(
    "query",
    [
        "selec ball_nbr from gold.ball_gap",
        "select from where",
        "select 1; select 2",
        "insert into gold.ball_gap select * from gold.ball_gap where false",
        "update gold.ball_gap set ball_nbr = ball_nbr where false",
        "delete from gold.ball_gap where false",
        "drop table if exists gold.contract_test",
        "create table if not exists gold.ball_gap (ball_nbr integer)",
    ],
)
async def test_query_sql_refuses_bad_sql_and_writes_with_a_reason(client, query):
    await refusal(client, "query_sql", query=query)
    # The refusal leaves the server working.
    assert (await answer(client, "query_sql", query="select 1 as one"))["rows"] == [[1]]
