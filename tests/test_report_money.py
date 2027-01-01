"""Tests for the report's money figures, on a few made-up contests."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest

from lotofacil.report import stats
from lotofacil.report.analysis import money
from lotofacil.report.data import Contest

NO_WINNERS = dict.fromkeys(stats.TIERS, 0)
NO_PRIZES = dict.fromkeys(stats.TIERS, 0.0)


def contest(
    number: int,
    day: date,
    collected: float,
    price: float,
    next_day: date | None = None,
    **winners: int,
) -> Contest:
    """A contest where each tier k in `winners` (as t15=...) had that many winners of R$ 10."""
    won = NO_WINNERS | {int(k[1:]): v for k, v in winners.items()}
    prizes = NO_PRIZES | {int(k[1:]): 10.0 for k in winners}
    return Contest(number, day, next_day, tuple(range(1, 16)), won, prizes, collected, price)


CONTESTS = [
    contest(1, date(2009, 1, 5), 0.0, 1.0),  # no money data yet
    contest(2, date(2009, 6, 1), 100.0, 1.0, t11=4),
    contest(3, date(2010, 3, 1), 300.0, 3.0, t11=2, t15=1),
    contest(4, date(2011, 2, 1), 600.0, 3.0, t11=6),
]


def test_partial_years_are_the_late_first_year_and_the_last_one():
    result = money(CONTESTS)
    assert result.first_contest == 2
    assert result.first_date == date(2009, 6, 1)
    assert result.partial_years == [2009, 2011]


def test_first_year_is_complete_when_money_data_starts_with_it():
    assert money(CONTESTS[1:]).partial_years == [2011]


@pytest.mark.parametrize(
    ("next_draw", "partial"),
    [
        (date(2011, 12, 31), [2009, 2011]),
        (date(2012, 1, 2), [2009]),  # the last draw of 2011 is already in the data
        (date(2008, 2, 1), [2009, 2011]),  # the source sends some wrong dates
        (None, [2009, 2011]),
    ],
)
def test_the_last_year_is_complete_when_the_next_draw_is_in_another_year(next_draw, partial):
    last = replace(CONTESTS[-1], next_draw_date=next_draw)
    assert money([*CONTESTS[:-1], last]).partial_years == partial


def test_value_per_bet_uses_the_winners_there_were():
    result = money(CONTESTS)
    # Current price R$ 3: contests 3 and 4, 300/3 + 600/3 = 300 simple bets.
    assert result.price_since == 3
    by_tier = {v.tier: v for v in result.value}
    assert by_tier[11].winners == 8
    assert by_tier[11].per_bet == pytest.approx(8 * 10.0 / 300)
    assert by_tier[11].expected_winners == pytest.approx(300 * stats.hits_probability(11))
    assert by_tier[15].per_bet == pytest.approx(10.0 / 300)
    assert result.expected_value == pytest.approx(9 * 10.0 / 300)
