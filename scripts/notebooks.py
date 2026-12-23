"""Write the report notebooks (notebooks/report.en.ipynb and its pt-BR and es-419 versions).

Each notebook rebuilds the statistics report step by step, with the same functions as
`uv run lotofacil report`, then tours every silver and gold table with one query each. The code
cells are the same in every language and live here; the markdown cells come from
scripts/notebooks.*.toml, and the description of each table and its columns from the dbt yml
files (through scripts/data_dictionary.py), so they never drift from the models.

    uv run python scripts/notebooks.py           # write and execute the three (needs the
                                                  # database and `uv sync --group notebook`)
    uv run python scripts/notebooks.py --check   # what pre-commit runs: no database needed

With --check it writes nothing and fails if a notebook's cells differ from what this script
writes, if a code cell was not executed or raised an error, or if an output holds a local path.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

import data_dictionary

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOKS = ROOT / "notebooks"
LANGUAGES = ("en", "pt-BR", "es-419")
TEXT = {lang: ROOT / "scripts" / f"notebooks.{lang}.toml" for lang in LANGUAGES}
# Outputs must not hold a path of the machine that ran them.
LOCAL_PATH = re.compile(r"/home/|/Users/|[A-Z]:\\\\Users")
TIMEOUT = 600  # seconds per cell

SETUP = '''\
import warnings
from dataclasses import asdict
from pathlib import Path

import itables.options
import pandas
import psycopg
from IPython.display import HTML, SVG, display
from itables import init_notebook_mode, show
from jinja2 import Environment, StrictUndefined

from lotofacil.report import analysis, stats
from lotofacil.report.build import OUTPUT, context, render
from lotofacil.report.data import GoldData, SimilarPair, contest_from_row, read_gold
from lotofacil.settings import Settings

init_notebook_mode(all_interactive=True, connected=True)
itables.options.display_logo_when_loading = False
maxBytes = "16KB"
warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")
LANG = "__LANG__"


def report_text(html):
    """A text of the report, with its numbers, as the report shows it."""
    display(HTML(html))


def report_table(head, rows):
    """A table of the report, formatted for LANG, as plain HTML (it shows on GitHub too)."""
    display(HTML(pandas.DataFrame(rows, columns=head).to_html(index=False, escape=False)))'''

CONNECTION = """\
ROOT = next(p for p in (Path.cwd(), *Path.cwd().parents) if (p / "pyproject.toml").exists())
settings = Settings(_env_file=ROOT / ".env")
conn = psycopg.connect(settings.database_conninfo, autocommit=True)"""

CONTESTS = '''\
contests_df = pandas.read_sql(
    """
    select
        contest_nbr,
        draw_dt,
        balls_sorted,
        tier_15_winner_qtty, tier_15_prize_amt,
        tier_14_winner_qtty, tier_14_prize_amt,
        tier_13_winner_qtty, tier_13_prize_amt,
        tier_12_winner_qtty, tier_12_prize_amt,
        tier_11_winner_qtty, tier_11_prize_amt,
        collected_amt,
        bet_price_amt
    from gold.cube_contest
    order by contest_nbr
    """,
    conn,
)
show(contests_df, maxBytes=maxBytes)'''

SIMILAR = '''\
similar_df = pandas.read_sql(
    """
    select
        contest_a_nbr,
        contest_a_draw_dt,
        contest_b_nbr,
        contest_b_draw_dt,
        shared_ball_qtty,
        shared_balls
    from gold.similar_contests
    order by contest_b_nbr, contest_a_nbr
    """,
    conn,
)
show(similar_df, maxBytes=maxBytes)'''

ANALYZE = """\
contests = [contest_from_row(row) for row in contests_df.itertuples(index=False, name=None)]
pairs = [
    SimilarPair(a, date_a, b, date_b, shared, tuple(balls))
    for a, date_a, b, date_b, shared, balls in similar_df.itertuples(index=False, name=None)
]
report = analysis.analyze(GoldData(contests, pairs))
ctx = context(report, LANG, Environment(undefined=StrictUndefined))
t = ctx["t"]
report_text(f"<h3>{t['title']}</h3><p>{t['data_line']}</p>")"""

ODDS = """\
odds_df = pandas.DataFrame(
    {
        "hits": stats.TIERS,
        "probability": [stats.hits_probability(k) for k in stats.TIERS],
        "one_in": [stats.odds_one_in(k) for k in stats.TIERS],
    }
)
show(odds_df, maxBytes=maxBytes)
report_text(f"<h3>{t['warning']['title']}</h3>{t['warning']['body']}")
report_table(t["warning"]["odds_head"], [[row["tier"], row["text"]] for row in ctx["odds"]])
report_text(t["warning"]["odds_any"])"""

READING = """report_text(t["reading"]["body"])"""

FAIRNESS = """\
fairness = report.fairness
tests_df = pandas.DataFrame(
    [
        {
            "test": key,
            "statistic": test.statistic,
            "df": test.df,
            "p_value": test.p_value,
            "holm_p_value": fairness.adjusted[key],
        }
        for key, test in fairness.tests.items()
    ]
)
show(tests_df, maxBytes=maxBytes)
report_text(t["fairness"]["intro"])
report_table(
    t["fairness"]["head"],
    [
        [r["name"], r["what"], r["statistic"], r["df"], r["p"], r["adjusted"], r["result"]]
        for r in ctx["tests"]
    ],
)"""

FREQUENCY_SQL = '''\
frequency_df = pandas.read_sql(
    """
    select
        ball as ball_nbr,
        count(*) as drawn_qtty
    from gold.cube_contest
    cross join unnest(balls_sorted) as ball
    group by ball
    order by ball
    """,
    conn,
)
assert frequency_df["drawn_qtty"].tolist() == fairness.frequency_counts
show(frequency_df, maxBytes=maxBytes)'''

SECTION = '''\
def report_section(key):
    """Text, chart and table of one test, as the report shows them."""
    section = next(s for s in ctx["distributions"] if s["key"] == key)
    report_text(section["body"])
    display(SVG(section["svg"]))
    report_table(section["table_head"], section["rows"])


report_section("frequency")'''

DISTRIBUTION = """\
show(pandas.DataFrame([asdict(b) for b in fairness.tests["__KEY__"].bins]), maxBytes=maxBytes)
report_section("__KEY__")"""

WINNERS = """\
money = report.money
show(pandas.DataFrame([asdict(w) for w in money.winners]), maxBytes=maxBytes)
report_text(t["winners"]["body"])
report_table(t["winners"]["head"], ctx["winners"])"""

MONEY_SQL = '''\
payout_df = pandas.read_sql(
    """
    select
        extract(year from draw_dt)::int as year_nbr,
        100 * sum(
            tier_15_winner_qtty * tier_15_prize_amt
            + tier_14_winner_qtty * tier_14_prize_amt
            + tier_13_winner_qtty * tier_13_prize_amt
            + tier_12_winner_qtty * tier_12_prize_amt
            + tier_11_winner_qtty * tier_11_prize_amt
        ) / sum(collected_amt) as payout_pct
    from gold.cube_contest
    where collected_amt > 0
    group by year_nbr
    order by year_nbr
    """,
    conn,
)
python_pct = pandas.Series(money.payout_by_year)
assert (payout_df.set_index("year_nbr")["payout_pct"] - python_pct).abs().max() < 1e-9
show(payout_df, maxBytes=maxBytes)
report_text(t["money"]["body"])
display(SVG(ctx["payout_svg"]))
report_table(t["money"]["table_year_head"], ctx["payout_rows"])
report_text(t["money"]["partial_note"])'''

VALUE = """\
show(pandas.DataFrame([asdict(v) for v in money.value]), maxBytes=maxBytes)
report_text(t["money"]["value_body"])
report_table(
    t["money"]["value_head"],
    [*ctx["value_rows"], [t["money"]["value_total"], "", "", ctx["value_total"]]],
)
report_text(t["money"]["price_note"])"""

SIMILARITY = """\
similarity = report.similarity
show(
    pandas.DataFrame(
        {
            "shared_ball_qtty": list(similarity.observed),
            "observed_pairs": list(similarity.observed.values()),
            "expected_pairs": list(similarity.expected.values()),
        }
    ),
    maxBytes=maxBytes,
)
report_text(t["similarity"]["body"])
report_table(t["similarity"]["head"], ctx["similarity_rows"])
report_text(f"<h4>{t['similarity']['examples_title']}</h4>")
report_table(t["similarity"]["examples_head"], ctx["example_rows"])"""

CHECK = """\
def connect():
    return psycopg.connect(settings.database_conninfo)


same_analysis = report == analysis.analyze(read_gold(connect))
same_report = all(
    (OUTPUT / path).read_text(encoding="utf-8") == html for path, html in render(report).items()
)
assert same_analysis
report_text(t["method"]["body"])
same_analysis, same_report"""

CLOSE = "conn.close()"

# One query per silver and gold table: (table, SQL). Each one is shown with the table's
# description from the dbt yml files and a note on what the query looks at.
TABLES = [
    ("silver.dim_ball", "select * from silver.dim_ball order by ball_nbr"),
    (
        "silver.dim_draw_position",
        "select * from silver.dim_draw_position order by draw_position_nbr",
    ),
    ("silver.dim_prize_tier", "select * from silver.dim_prize_tier order by prize_tier_nbr desc"),
    (
        "silver.dim_date",
        """
    select
        d.day_of_week_nbr,
        d.day_of_week_nm,
        count(*) as contest_qtty,
        count(*) filter (where d.holiday_flg) as holiday_contest_qtty
    from silver.dim_contest as c
    inner join silver.dim_date as d on c.draw_dim_date_id = d.dim_date_id
    group by d.day_of_week_nbr, d.day_of_week_nm
    order by d.day_of_week_nbr
    """,
    ),
    (
        "silver.dim_location",
        """
    select
        l.location_nm,
        l.city_nm,
        l.state_cd,
        count(*) as contest_qtty,
        min(c.contest_nbr) as first_contest_nbr,
        max(c.contest_nbr) as last_contest_nbr
    from silver.dim_contest as c
    inner join silver.dim_location as l on c.dim_location_id = l.dim_location_id
    group by l.location_nm, l.city_nm, l.state_cd
    order by contest_qtty desc
    limit 10
    """,
    ),
    (
        "silver.dim_contest",
        """
    select
        c.contest_nbr,
        d.date_dt as draw_dt,
        d.day_of_week_nm,
        c.is_accumulated_flg,
        c.independence_day_flg,
        c.previous_contest_nbr,
        c.next_contest_nbr
    from silver.dim_contest as c
    inner join silver.dim_date as d on c.draw_dim_date_id = d.dim_date_id
    order by c.contest_nbr desc
    limit 10
    """,
    ),
    (
        "silver.fact_ball_draws",
        """
    select
        f.dim_contest_id as contest_nbr,
        p.draw_position_nbr,
        p.draw_position_nm,
        b.ball_nbr,
        b.ball_nm
    from silver.fact_ball_draws as f
    inner join silver.dim_draw_position as p on f.dim_draw_position_id = p.dim_draw_position_id
    inner join silver.dim_ball as b on f.dim_ball_id = b.dim_ball_id
    where f.dim_contest_id = (select max(dim_contest_id) from silver.dim_contest)
    order by p.draw_position_nbr
    """,
    ),
    (
        "silver.fact_prize_tiers",
        """
    select
        t.prize_tier_nbr,
        t.prize_tier_desc,
        sum(f.winner_qtty) as winner_qtty,
        round(sum(f.winner_qtty * f.prize_amt) / nullif(sum(f.winner_qtty), 0), 2)
            as prize_per_winner_avg
    from silver.fact_prize_tiers as f
    inner join silver.dim_prize_tier as t on f.dim_prize_tier_id = t.dim_prize_tier_id
    inner join silver.fact_contest_summary as s on f.dim_contest_id = s.dim_contest_id
    where s.collected_amt > 0
    group by t.prize_tier_nbr, t.prize_tier_desc
    order by t.prize_tier_nbr desc
    """,
    ),
    (
        "silver.fact_contest_summary",
        """
    select
        c.contest_nbr,
        d.date_dt as draw_dt,
        c.independence_day_flg,
        s.collected_amt,
        s.bet_price_amt,
        round(s.collected_amt / s.bet_price_amt) as simple_bet_qtty
    from silver.fact_contest_summary as s
    inner join silver.dim_contest as c on s.dim_contest_id = c.dim_contest_id
    inner join silver.dim_date as d on c.draw_dim_date_id = d.dim_date_id
    order by s.collected_amt desc
    limit 10
    """,
    ),
    (
        "silver.fact_winning_municipalities",
        """
    select
        l.state_cd,
        count(distinct w.dim_contest_id) as contest_qtty,
        sum(w.winner_qtty) as winner_qtty
    from silver.fact_winning_municipalities as w
    inner join silver.dim_location as l on w.dim_location_id = l.dim_location_id
    group by l.state_cd
    order by winner_qtty desc
    limit 10
    """,
    ),
    (
        "gold.cube_contest",
        """
    select
        contest_nbr,
        draw_dt,
        draw_day_of_week_nm,
        city_nm,
        state_cd,
        balls_sorted,
        tier_15_winner_qtty,
        tier_15_prize_amt,
        is_accumulated_flg
    from gold.cube_contest
    order by contest_nbr desc
    limit 10
    """,
    ),
    (
        "gold.similar_contests",
        """
    select
        shared_ball_qtty,
        count(*) as pair_qtty,
        min(contest_b_nbr - contest_a_nbr) as distance_min,
        round(avg(contest_b_nbr - contest_a_nbr)) as distance_avg,
        round(((select count(*) from gold.cube_contest) + 1) / 3.0) as random_pair_distance_avg
    from gold.similar_contests
    group by shared_ball_qtty
    order by shared_ball_qtty
    """,
    ),
    (
        "gold.ball_frequency",
        """
    select
        ball_nbr,
        total_pct,
        last_10_years_pct,
        last_1_year_pct,
        last_25_contests_pct
    from gold.ball_frequency
    order by ball_nbr
    """,
    ),
    ("gold.ball_gap", "select * from gold.ball_gap order by ball_nbr"),
    (
        "gold.ball_quintets",
        """
    select
        count(*) as quintet_qtty,
        min(together_qtty) as together_min,
        round(avg(together_qtty), 1) as together_avg,
        max(together_qtty) as together_max,
        round(avg(together_pct), 3) as together_pct_avg,
        round(100.0 * 3003 / 53130, 3) as fair_draw_pct
    from gold.ball_quintets
    """,
    ),
]


def query_cell(sql: str) -> str:
    """Write a code cell that runs one query and shows its result.

    Args:
        sql: The query. On one line it becomes a string in double quotes, so it cannot have any;
            over several lines it is kept as it is laid out in `TABLES`.

    Returns:
        The cell's Python source.
    """
    if "\n" not in sql:
        return f'df = pandas.read_sql("{sql}", conn)\nshow(df, maxBytes=maxBytes)'
    body = "\n".join(line.rstrip() for line in sql.strip("\n").splitlines())
    read = f'df = pandas.read_sql(\n    """\n{body}\n    """,\n    conn,\n)'
    return f"{read}\nshow(df, maxBytes=maxBytes)"


def table_markdown(table: data_dictionary.Table, note: str, column_head: str, lang: str) -> str:
    """Write the markdown cell that introduces a table.

    Args:
        table: The table, from the dbt yml files.
        note: What the query below the cell looks at, from the notebooks' texts.
        column_head: The header row of the columns' table, in the language.
        lang: One of `LANGUAGES`.

    Returns:
        The table's name as a heading, its description, the note and its columns.
    """
    lines = [f"### `{table.schema}.{table.name}`", "", data_dictionary.code(table.text[lang])]
    lines += ["", note.strip(), "", column_head, "|---|---|"]
    lines += [f"| `{name}` | {data_dictionary.code(text[lang])} |" for name, text in table.columns]
    return "\n".join(lines)


def cells(lang: str) -> list[tuple[str, str, str]]:
    """List the notebook's cells in one language, from top to bottom.

    Args:
        lang: One of `LANGUAGES`.

    Returns:
        One (id, cell type, source) per cell, where the type is `markdown` or `code`.

    Raises:
        SystemExit: A table or column in the dbt yml files lacks a description in any language.
    """
    t = tomllib.loads(TEXT[lang].read_text(encoding="utf-8"))
    errors: list[str] = []
    tables = {f"{x.schema}.{x.name}": x for x in data_dictionary.read_tables(errors)}
    if errors:
        raise SystemExit("\n".join(errors))
    dictionary = tomllib.loads(data_dictionary.TEXT[lang].read_text(encoding="utf-8"))

    def md(key: str) -> tuple[str, str, str]:
        """A markdown cell with the text the TOML has under `key`."""
        return (key, "markdown", t[key].strip())

    def code(key: str, source: str) -> tuple[str, str, str]:
        """A code cell with the notebook's language filled in."""
        return (f"{key}-code", "code", source.replace("__LANG__", lang))

    out = [
        md("intro"),
        md("setup"),
        code("setup", SETUP),
        md("connection"),
        code("connection", CONNECTION),
        md("contests"),
        code("contests", CONTESTS),
        md("similar"),
        code("similar", SIMILAR),
        md("analyze"),
        code("analyze", ANALYZE),
        md("odds"),
        code("odds", ODDS),
        md("reading"),
        code("reading", READING),
        md("fairness"),
        code("fairness", FAIRNESS),
        md("frequency"),
        code("frequency-sql", FREQUENCY_SQL),
        code("frequency", SECTION),
    ]
    for key in ("odd", "sum", "runs"):
        out += [md(key), code(key, DISTRIBUTION.replace("__KEY__", key))]
    out += [
        md("winners"),
        code("winners", WINNERS),
        md("money"),
        code("money", MONEY_SQL),
        md("value"),
        code("value", VALUE),
        md("similarity"),
        code("similarity", SIMILARITY),
        md("check"),
        code("check", CHECK),
        md("tables"),
    ]
    for full, sql in TABLES:
        key = full.replace(".", "-").replace("_", "-")
        note = t["table"][full.split(".")[1]]
        text = table_markdown(tables[full], note, dictionary["column_head"], lang)
        out.append((key, "markdown", text))
        out.append(code(key, query_cell(sql)))
    out.append(code("close", CLOSE))
    return out


def notebook(lang: str) -> dict:
    """Build a notebook with no outputs yet.

    Args:
        lang: One of `LANGUAGES`.

    Returns:
        The notebook as the JSON object of the .ipynb format (version 4.5).
    """

    def cell(cell_id: str, kind: str, source: str) -> dict:
        """Convert a cell to its .ipynb object."""
        lines = source.splitlines(keepends=True)
        if kind == "markdown":
            return {"cell_type": kind, "id": cell_id, "metadata": {}, "source": lines}
        return {
            "cell_type": kind,
            "execution_count": None,
            "id": cell_id,
            "metadata": {},
            "outputs": [],
            "source": lines,
        }

    return {
        "cells": [cell(*c) for c in cells(lang)],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3 (ipykernel)",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def path_of(lang: str) -> Path:
    """Path of a language's notebook, which may not exist yet."""
    return NOTEBOOKS / f"report.{lang}.ipynb"


def write(lang: str) -> None:
    """Write one notebook and run it top to bottom in a fresh kernel, outputs included.

    Needs the built database and the `notebook` dependency group. The file is written only after
    every cell has run.

    Args:
        lang: One of `LANGUAGES`.

    Raises:
        nbclient.exceptions.CellExecutionError: A cell raised an error.
        nbclient.exceptions.CellTimeoutError: A cell ran for longer than TIMEOUT.
    """
    import nbformat
    from nbclient import NotebookClient

    nb = nbformat.reads(json.dumps(notebook(lang)), as_version=4)
    nbformat.validate(nb)
    NOTEBOOKS.mkdir(exist_ok=True)
    NotebookClient(
        nb,
        timeout=TIMEOUT,
        kernel_name="python3",
        record_timing=False,
        resources={"metadata": {"path": str(NOTEBOOKS)}},
    ).execute()
    # Only the language name: the kernel's version differs from one machine to the next.
    nb.metadata["language_info"] = {"name": "python"}
    nbformat.write(nb, path_of(lang))


def problems(lang: str) -> list[str]:
    """Compare a committed notebook with what this script writes, without running it.

    Args:
        lang: One of `LANGUAGES`.

    Returns:
        One message per problem: the file is missing, its cells differ, a code cell was not
        executed or raised an error, or an output holds a local path. Empty when all is well.
    """
    path = path_of(lang)
    name = path.relative_to(ROOT)
    if not path.exists():
        return [f"{name}: missing"]
    text = path.read_text(encoding="utf-8")
    committed = json.loads(text)["cells"]
    found = []
    expected = [(c["id"], c["cell_type"], "".join(c["source"])) for c in notebook(lang)["cells"]]
    actual = [(c.get("id"), c["cell_type"], "".join(c["source"])) for c in committed]
    if actual != expected:
        found.append(f"{name}: cells differ from scripts/notebooks.py")
    for c in committed:
        if c["cell_type"] != "code":
            continue
        if c.get("execution_count") is None:
            found.append(f"{name}: cell {c.get('id')} was not executed")
        if any(o.get("output_type") == "error" for o in c.get("outputs", [])):
            found.append(f"{name}: cell {c.get('id')} raised an error")
    if LOCAL_PATH.search(text):
        found.append(f"{name}: an output holds a local path")
    return found


def main() -> int:
    """Write the notebooks, or only check them with --check.

    Returns:
        The exit code: 0 when done, 1 when --check found a problem.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if a notebook is stale")
    parser.add_argument("--lang", choices=LANGUAGES, action="append", help="only this language")
    args = parser.parse_args()
    languages = args.lang or LANGUAGES
    if args.check:
        found = [p for lang in languages for p in problems(lang)]
        for problem in found:
            print(problem, file=sys.stderr)
        if found:
            print("Run: uv run python scripts/notebooks.py", file=sys.stderr)
        return 1 if found else 0
    for lang in languages:
        write(lang)
        print(f"wrote {path_of(lang).relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
