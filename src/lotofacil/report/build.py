"""Builds the static report: docs/report/index.html (English), pt-br/ and es-419/ under it.

Reads the gold tables, runs the analysis, draws the charts and fills the template with the texts
of each language. The output depends only on the data, so it is committed, and with check=True
the build fails when the committed files differ from what the data gives.
"""

from __future__ import annotations

import shutil
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from lotofacil.report import charts
from lotofacil.report import formatting as fmt
from lotofacil.report.analysis import SIGNIFICANCE, SUM_GROUPS, Report, analyze
from lotofacil.report.data import read_gold

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUTPUT = ROOT / "docs" / "report"
LOGO = ROOT / "docs" / "assets" / "logo-wordmark.svg"
LANGUAGES = {
    "en": Path("index.html"),
    "pt-BR": Path("pt-br") / "index.html",
    "es-419": Path("es-419") / "index.html",
}


def load_texts(lang: str) -> dict[str, Any]:
    """Read the report's texts in one language, with their Jinja placeholders still in them.

    Args:
        lang: One of `LANGUAGES`.

    Returns:
        The parsed TOML of `texts/<lang>.toml`.
    """
    return tomllib.loads((HERE / "texts" / f"{lang}.toml").read_text(encoding="utf-8"))


def fill(texts: Any, render: Callable[[str], str]) -> Any:
    """Pass every string in the texts through a function, keeping the structure.

    Args:
        texts: Parsed TOML: tables, lists and values, nested to any depth.
        render: What to apply to each string.

    Returns:
        A copy with the strings replaced. Keys and values of other types stay as they are.
    """
    if isinstance(texts, dict):
        return {k: fill(v, render) for k, v in texts.items()}
    if isinstance(texts, list):
        return [fill(v, render) for v in texts]
    return render(texts) if isinstance(texts, str) else texts


def context(report: Report, lang: str, env: Environment) -> dict[str, Any]:
    """Format everything the template needs in one language.

    The notebooks use it too, to show the same texts and tables as the report.

    Args:
        report: The numbers, from `analyze`.
        lang: One of `LANGUAGES`.
        env: Jinja environment that renders the placeholders inside the texts.

    Returns:
        The template's variables: `t` (the texts, filled in), the rows of each table as formatted
        text and the charts as inline SVG.
    """

    def n(value: float, decimals: int = 0) -> str:
        """Format a number for the language."""
        return fmt.number(value, lang, decimals)

    fairness, money, similarity = report.fairness, report.money, report.similarity
    top = next(v for v in money.value if v.tier == 15)  # the 15-hit tier
    shared = {
        "contests": n(report.contests),
        "first_contest": str(money.first_contest),
        "money_contests": n(money.contests),
        "first_date": fmt.day(report.first.draw_date, lang),
        "last_contest": str(report.last.number),
        "last_date": fmt.day(report.last.draw_date, lang),
        "tests": n(len(fairness.tests)),
        "odds": n(report.any_prize_odds, 2),
        "bets": n(money.bets),
        "payout_total": fmt.percent(money.payout_total, lang),
        "price": fmt.money(money.price, lang),
        "price_since": str(money.price_since),
        "price_contests": n(money.price_contests),
        "expected_value": fmt.money(money.expected_value, lang),
        "return_pct": fmt.percent(100 * money.expected_value / money.price, lang),
        "loss": fmt.money(money.price - money.expected_value, lang),
        "money_first_date": fmt.day(money.first_date, lang),
        "money_first_year": str(money.first_date.year),
        "first_year_partial": money.first_date.year in money.partial_years,
        "last_year": str(report.last.draw_date.year),
        "last_year_partial": report.last.draw_date.year in money.partial_years,
        "winners_15": n(top.winners),
        "expected_winners_15": n(top.expected_winners),
        "per_bet_15": fmt.money(top.per_bet, lang, 4),
        "odds_times_prize_15": fmt.money(top.probability * top.average_prize, lang, 4),
        "pairs": n(similarity.pairs),
        "any_identical": similarity.observed[15] > 0,
        "identical_15": n(similarity.observed[15]),
        "expected_15": n(similarity.expected[15], 1),
        "no_identical": fmt.percent(100 * similarity.chance_of_no_identical, lang, 0),
        "groups": n(SUM_GROUPS),
    }

    def section(key: str) -> dict[str, Any]:
        """Placeholders of a test's section: whether it is significant, and its adjusted p-value."""
        return {
            "significant": fairness.adjusted[key] < SIGNIFICANCE,
            "adjusted": fmt.p_value(fairness.adjusted[key], lang).replace("<", "&lt;"),
        }

    counts = fairness.frequency_counts
    sections = {
        "frequency": section("frequency")
        | {
            "expected": n(fairness.frequency_expected, 1),
            "max_count": n(max(counts)),
            "min_count": n(min(counts)),
            "spread": n(max(counts) - min(counts)),
        },
        "odd": section("odd"),
        "sum": section("sum"),
        "runs": section("runs"),
    }
    raw = load_texts(lang)
    t = {
        key: fill(
            value, lambda s, key=key: env.from_string(s).render(shared | sections.get(key, {}))
        )
        for key, value in raw.items()
    }

    def odds_text(probability: float, tier: int) -> str:
        """Write "1 in x" in the language, without decimals only for the 15-hit tier."""
        return env.from_string(raw["warning"]["odds_row"]).render(
            odds=n(1 / probability, 0 if tier == 15 else 2)
        )

    def p_text(value: float) -> str:
        """Format a p-value for HTML, with its "<" escaped."""
        return fmt.p_value(value, lang).replace("<", "&lt;")

    odds = [{"tier": k, "text": odds_text(1 / report.odds[k], k)} for k in report.odds]

    tests = []
    for key, test in fairness.tests.items():
        significant = fairness.adjusted[key] < SIGNIFICANCE
        tests.append(
            {
                "key": key,
                "name": t["fairness"]["tests"][key]["name"],
                "what": t["fairness"]["tests"][key]["what"],
                "statistic": n(test.statistic, 1),
                "df": test.df,
                "p": p_text(test.p_value),
                "adjusted": p_text(fairness.adjusted[key]),
                "significant": significant,
                "result": t["fairness"]["flag"] if significant else t["fairness"]["ok"],
            }
        )

    def distribution_rows(key: str) -> list[list[str]]:
        """Rows of a distribution's table: value (or range, for the sum), observed and expected."""
        dist = fairness.distributions[key]
        values = sorted(set(dist.expected) | set(dist.observed))
        if key == "sum":
            return [[f"{b.low}–{b.high}", n(b.observed), n(b.expected, 1)] for b in dist.test.bins]
        return [[str(v), n(dist.observed.get(v, 0)), n(dist.expected.get(v, 0), 1)] for v in values]

    distributions = [
        {
            "key": "frequency",
            "title": t["frequency"]["title"],
            "body": t["frequency"]["body"],
            "svg": charts.ball_frequency(
                counts,
                fairness.frequency_expected,
                fairness.frequency_sd,
                t["frequency"]["chart"],
                lang,
            ),
            "table_head": t["frequency"]["table_head"],
            "rows": [
                [str(i + 1), n(c), n(fairness.frequency_expected, 1)] for i, c in enumerate(counts)
            ],
        }
    ]
    for key in ("odd", "sum", "runs"):
        distributions.append(
            {
                "key": key,
                "title": t[key]["title"],
                "body": t[key]["body"],
                "svg": charts.distribution(
                    fairness.distributions[key],
                    t[key]["chart"],
                    lang,
                    group=5 if key == "sum" else 1,
                ),
                "table_head": [
                    t[key]["chart"]["x"],
                    t[key]["chart"]["observed"],
                    t[key]["chart"]["expected"],
                ],
                "rows": distribution_rows(key),
            }
        )

    return {
        "t": t,
        "asset_prefix": "" if lang == "en" else "../",
        "odds": odds,
        "tests": tests,
        "distributions": distributions,
        "winners": [
            [
                str(w.tier),
                odds_text(w.probability, w.tier),
                n(w.expected),
                n(w.observed),
                n(w.observed / w.expected, 3),
            ]
            for w in money.winners
        ],
        "payout_svg": charts.payout_by_year(
            money.payout_by_year, t["money"]["chart"], lang, money.partial_years
        ),
        "partial_years": money.partial_years,
        "payout_rows": [
            (f"{y}*" if y in money.partial_years else str(y), fmt.percent(v, lang))
            for y, v in money.payout_by_year.items()
        ],
        "value_rows": [
            [
                str(v.tier),
                odds_text(v.probability, v.tier),
                fmt.money(v.average_prize, lang),
                fmt.money(v.per_bet, lang, 4),
            ]
            for v in money.value
        ],
        "value_total": fmt.money(money.expected_value, lang, 4),
        "similarity_rows": [
            [str(k), n(similarity.observed[k]), n(similarity.expected[k], 1)] for k in (13, 14, 15)
        ],
        "example_rows": [
            [
                str(p.contest_a),
                fmt.day(p.date_a, lang),
                str(p.contest_b),
                fmt.day(p.date_b, lang),
                ", ".join(f"{b:02d}" for b in p.shared_balls),
            ]
            for p in similarity.examples
        ],
    }


def render(report: Report) -> dict[Path, str]:
    """Render the report's page in every language.

    Args:
        report: The numbers, from `analyze`.

    Returns:
        Path of each page, relative to the report's folder -> its HTML.

    Raises:
        jinja2.UndefinedError: The template or a text uses a name that `context` does not give.
    """
    env = Environment(
        loader=FileSystemLoader(HERE / "templates"),
        undefined=StrictUndefined,
        autoescape=False,  # the texts are ours and carry HTML on purpose
        keep_trailing_newline=True,
    )
    template = env.get_template("report.html.j2")
    return {path: template.render(context(report, lang, env)) for lang, path in LANGUAGES.items()}


def build(output: Path = OUTPUT, check: bool = False) -> list[Path]:
    """Build the report from the gold tables and write the files that changed.

    Args:
        output: Folder of the report, created when missing.
        check: Whether to write nothing and only compare, as CI does with the committed files.

    Returns:
        The files that were missing or different: written, or out of date with `check`. A file the
        report no longer has is neither removed nor listed.

    Raises:
        duckdb.Error: The database file does not exist or has no gold tables.
    """
    files = render(analyze(read_gold()))
    files[Path("assets") / "logo-wordmark.svg"] = LOGO.read_text(encoding="utf-8")
    changed = []
    for relative, content in files.items():
        path = output / relative
        if path.exists() and path.read_text(encoding="utf-8") == content:
            continue
        changed.append(path)
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            if relative.suffix == ".svg":
                shutil.copyfile(LOGO, path)
            else:
                path.write_text(content, encoding="utf-8")
    return changed
