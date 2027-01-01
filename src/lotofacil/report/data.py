"""Reads what the report needs from the gold tables, and nothing else."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date

import duckdb

from lotofacil.db import get_connection
from lotofacil.report.stats import TIERS


@dataclass(frozen=True)
class Contest:
    """One row of gold.cube_contest, reduced to the columns the report uses.

    Attributes:
        number: Contest number.
        draw_date: Date of the draw.
        next_draw_date: Date the source gives for the next draw. None when it is null.
        balls: The 15 balls drawn, in ascending order.
        winners: Tier (hits) -> winning bets.
        prizes: Tier (hits) -> prize per winning bet, BRL.
        collected: Money collected, BRL. It is 0 before contest 429, where the source has none.
        bet_price: Price of the minimum bet, BRL.
    """

    number: int
    draw_date: date
    next_draw_date: date | None
    balls: tuple[int, ...]
    winners: dict[int, int]
    prizes: dict[int, float]
    collected: float
    bet_price: float


@dataclass(frozen=True)
class SimilarPair:
    """One row of gold.similar_contests.

    Attributes:
        contest_a: Number of the earlier contest.
        date_a: Its draw date.
        contest_b: Number of the later contest.
        date_b: Its draw date.
        shared: Balls in common, from 13 to 15.
        shared_balls: Those balls.
    """

    contest_a: int
    date_a: date
    contest_b: int
    date_b: date
    shared: int
    shared_balls: tuple[int, ...]


@dataclass(frozen=True)
class GoldData:
    """What the report reads from the database.

    Attributes:
        contests: Every contest, in contest order.
        similar_pairs: Every pair sharing 13 or more balls, ordered by the later contest and then
            by the earlier one.
    """

    contests: list[Contest]
    similar_pairs: list[SimilarPair]


CONTESTS_SQL = f"""
select
    contest_nbr,
    draw_dt,
    next_draw_dt,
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
    connect: Callable[[], AbstractContextManager[duckdb.DuckDBPyConnection]] = get_connection,
) -> GoldData:
    """Read every contest and every similar pair from the database.

    Args:
        connect: What opens the connection. The MCP server passes its own, with limits.

    Returns:
        The contests and the pairs, in order.

    Raises:
        duckdb.Error: The database file does not exist or has no gold tables.
    """
    with connect() as conn:
        contests = [contest_from_row(row) for row in conn.execute(CONTESTS_SQL).fetchall()]
        pairs = [
            SimilarPair(a, da, b, db, shared, tuple(balls))
            for a, da, b, db, shared, balls in conn.execute(SIMILAR_SQL).fetchall()
        ]
    return GoldData(contests, pairs)


def contest_from_row(row: tuple) -> Contest:
    """Convert a row of `CONTESTS_SQL` to a Contest.

    Args:
        row: The columns in the query's order: number, date, next draw's date, balls, winners and
            prize of each tier from 15 to 11 hits, money collected and bet price.

    Returns:
        The contest, with its amounts as floats and a null winner count, prize or collected amount
        as 0.
    """
    number, draw_date, next_draw_date, balls, *tiers, collected, bet_price = row
    winners = {k: int(tiers[2 * i] or 0) for i, k in enumerate(TIERS)}
    prizes = {k: float(tiers[2 * i + 1] or 0) for i, k in enumerate(TIERS)}
    return Contest(
        number,
        draw_date,
        next_draw_date,
        tuple(balls),
        winners,
        prizes,
        float(collected or 0),
        float(bet_price),
    )
