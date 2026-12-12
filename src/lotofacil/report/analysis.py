"""Turns the gold data into the numbers the report shows. Pure: no database, no formatting."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date
from math import exp, sqrt

from lotofacil.report import stats
from lotofacil.report.data import Contest, GoldData, SimilarPair

SIGNIFICANCE = 0.05
SUM_GROUPS = 10
EXAMPLE_PAIRS = 10


@dataclass(frozen=True)
class Distribution:
    """Observed and expected counts of one property of the draw, value by value."""

    observed: dict[int, int]
    expected: dict[int, float]
    test: stats.TestResult


@dataclass(frozen=True)
class Fairness:
    frequency_counts: list[int]  # ball 1..25
    frequency_expected: float
    frequency_sd: float  # standard deviation of one ball's count
    tests: dict[str, stats.TestResult]  # name -> test
    adjusted: dict[str, float]  # name -> Holm-adjusted p-value
    distributions: dict[str, Distribution]  # odd, sum, runs


@dataclass(frozen=True)
class TierWinners:
    tier: int
    probability: float
    observed: int
    expected: float


@dataclass(frozen=True)
class TierValue:
    tier: int
    probability: float
    average_prize: float  # money paid in the tier / its winners
    per_bet: float  # money paid in the tier / simple-bet equivalents sold
    winners: int  # winners in the tier at the current price
    expected_winners: float  # simple-bet equivalents * probability


@dataclass(frozen=True)
class Money:
    first_contest: int  # first contest with money data
    first_date: date
    contests: int
    bets: float  # simple-bet equivalents: collected / price
    winners: list[TierWinners]
    payout_by_year: dict[int, float]  # year -> % of collected paid out in prizes
    partial_years: list[int]  # years the data covers only in part (first and last)
    payout_total: float  # same, over every contest with money data
    price: float  # current price of the minimum bet
    price_since: int  # first contest at that price
    price_contests: int
    value: list[TierValue]
    expected_value: float  # BRL that went back as prizes per bet, at the current price


@dataclass(frozen=True)
class Similarity:
    observed: dict[int, int]  # shared balls (13, 14, 15) -> pairs
    expected: dict[int, float]
    pairs: int
    chance_of_no_identical: float  # Poisson approximation
    examples: list[SimilarPair]  # the latest pairs sharing 14 balls


@dataclass(frozen=True)
class Report:
    contests: int
    first: Contest
    last: Contest
    odds: dict[int, float]  # tier -> "1 in x"
    any_prize_odds: float
    fairness: Fairness
    money: Money
    similarity: Similarity


def analyze(data: GoldData) -> Report:
    contests = data.contests
    return Report(
        contests=len(contests),
        first=contests[0],
        last=contests[-1],
        odds={k: stats.odds_one_in(k) for k in stats.TIERS},
        any_prize_odds=1 / stats.any_prize_probability(),
        fairness=fairness(contests),
        money=money(contests),
        similarity=similarity(len(contests), data.similar_pairs),
    )


def fairness(contests: list[Contest]) -> Fairness:
    n = len(contests)
    counts = [0] * stats.BALLS
    for contest in contests:
        for ball in contest.balls:
            counts[ball - 1] += 1
    p = stats.DRAWN / stats.BALLS

    def distribution(values: list[int], pmf: dict[int, float], grouped: bool) -> Distribution:
        observed = dict(Counter(values))
        bins = (
            stats.quantile_bins(observed, pmf, n, SUM_GROUPS)
            if grouped
            else stats.pool_bins(observed, pmf, n)
        )
        return Distribution(observed, {k: v * n for k, v in pmf.items()}, stats.chi_square(bins))

    distributions = {
        "odd": distribution(
            [sum(b % 2 for b in c.balls) for c in contests], stats.odd_count_pmf(), False
        ),
        "sum": distribution([sum(c.balls) for c in contests], stats.sum_pmf(), True),
        "runs": distribution(
            [stats.count_runs(c.balls) for c in contests], stats.runs_pmf(), False
        ),
    }
    tests = {"frequency": stats.ball_frequency_test(counts, n)}
    tests |= {name: d.test for name, d in distributions.items()}
    adjusted = dict(zip(tests, stats.holm([t.p_value for t in tests.values()]), strict=True))
    return Fairness(counts, n * p, sqrt(n * p * (1 - p)), tests, adjusted, distributions)


def money(contests: list[Contest]) -> Money:
    paid = [c for c in contests if c.collected > 0]
    bets = sum(c.collected / c.bet_price for c in paid)
    winners = [
        TierWinners(
            k,
            stats.hits_probability(k),
            sum(c.winners[k] for c in paid),
            sum(c.collected / c.bet_price for c in paid) * stats.hits_probability(k),
        )
        for k in stats.TIERS
    ]

    by_year: dict[int, list[float]] = {}
    for c in paid:
        totals = by_year.setdefault(c.draw_date.year, [0.0, 0.0])
        totals[0] += payout(c)
        totals[1] += c.collected
    payout_by_year = {year: 100 * p / t for year, (p, t) in sorted(by_year.items())}
    payout_total = 100 * sum(payout(c) for c in paid) / sum(c.collected for c in paid)
    # The first year is partial when money data starts after its first contest. The last year is
    # always the one in progress: its share is from the draws so far.
    first_year, last_year = paid[0].draw_date.year, paid[-1].draw_date.year
    partial_years = [last_year]
    starts_late = any(
        c.draw_date.year == first_year and c.number < paid[0].number for c in contests
    )
    if starts_late and first_year != last_year:
        partial_years.insert(0, first_year)

    price = contests[-1].bet_price
    era = [c for c in paid if c.bet_price == price]
    era_bets = sum(c.collected / c.bet_price for c in era)
    value = []
    for k in stats.TIERS:
        paid_k = sum(c.winners[k] * c.prizes[k] for c in era)
        winners_k = sum(c.winners[k] for c in era)
        value.append(
            TierValue(
                k,
                stats.hits_probability(k),
                paid_k / winners_k if winners_k else 0.0,
                paid_k / era_bets,
                winners_k,
                era_bets * stats.hits_probability(k),
            )
        )
    return Money(
        first_contest=paid[0].number,
        first_date=paid[0].draw_date,
        contests=len(paid),
        bets=bets,
        winners=winners,
        payout_by_year=payout_by_year,
        partial_years=partial_years,
        payout_total=payout_total,
        price=price,
        price_since=era[0].number,
        price_contests=len(era),
        value=value,
        expected_value=sum(v.per_bet for v in value),
    )


def payout(contest: Contest) -> float:
    """Prizes paid in a contest, BRL: winners times prize, over every tier."""
    return sum(contest.winners[k] * contest.prizes[k] for k in stats.TIERS)


def similarity(contests: int, pairs: list[SimilarPair]) -> Similarity:
    observed = {k: 0 for k in (13, 14, 15)}
    for pair in pairs:
        observed[pair.shared] += 1
    expected = {k: stats.expected_similar_pairs(contests, k) for k in observed}
    examples = [p for p in reversed(pairs) if p.shared == 14][:EXAMPLE_PAIRS]
    return Similarity(
        observed,
        expected,
        contests * (contests - 1) // 2,
        exp(-expected[15]),
        examples,
    )


def data_date(report: Report) -> date:
    return report.last.draw_date
