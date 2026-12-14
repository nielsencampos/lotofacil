"""Reads what the report needs from the gold tables, and nothing else."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date

import psycopg

from lotofacil.db import get_connection
from lotofacil.report.stats import TIERS


@dataclass(frozen=True)
class Contest:
    """One row of gold.cube_contest, reduced to the columns the report uses."""

    number: int
    draw_date: date
    balls: tuple[int, ...]
    winners: dict[int, int]  # tier (hits) -> winning bets
    prizes: dict[int, float]  # tier (hits) -> prize per winning bet, BRL
    collected: float  # BRL; 0 before contest 429, the source has no money data there
    bet_price: float  # BRL, price of the minimum bet


@dataclass(frozen=True)
class SimilarPair:
    """One row of gold.similar_contests."""

    contest_a: int
    date_a: date
    contest_b: int
    date_b: date
    shared: int
    shared_balls: tuple[int, ...]


@dataclass(frozen=True)
class GoldData:
    contests: list[Contest]
    similar_pairs: list[SimilarPair]


CONTESTS_SQL = f"""
select
    contest_nbr,
    draw_dt,
    balls_sorted,
    {", ".join(f"tier_{k}_winner_qtty, tier_{k}_prize_amt" for k in TIERS)},
    collected_amt,
    bet_price_amt
from gold.cube_contest
order by contest_nbr
"""

SIMILAR_SQL = """
select
    contest_a_nbr,
    contest_a_draw_dt,
    contest_b_nbr,
    contest_b_draw_dt,
    shared_ball_qtty,
    shared_balls
from gold.similar_contests
order by contest_b_nbr, contest_a_nbr
"""


def read_gold(
    connect: Callable[[], AbstractContextManager[psycopg.Connection]] = get_connection,
) -> GoldData:
    """Every contest and every similar pair, from PostgreSQL (the MCP server passes its own
    read-only connection)."""
    with connect() as conn:
        contests = [contest_from_row(row) for row in conn.execute(CONTESTS_SQL).fetchall()]
        pairs = [
            SimilarPair(a, da, b, db, shared, tuple(balls))
            for a, da, b, db, shared, balls in conn.execute(SIMILAR_SQL).fetchall()
        ]
    return GoldData(contests, pairs)


def contest_from_row(row: tuple) -> Contest:
    number, draw_date, balls, *tiers, collected, bet_price = row
    winners = {k: int(tiers[2 * i] or 0) for i, k in enumerate(TIERS)}
    prizes = {k: float(tiers[2 * i + 1] or 0) for i, k in enumerate(TIERS)}
    return Contest(
        number,
        draw_date,
        tuple(balls),
        winners,
        prizes,
        float(collected or 0),
        float(bet_price),
    )
