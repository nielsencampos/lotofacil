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
    """Observed and expected counts of one property of the draw, value by value.

    Attributes:
        observed: Value -> contests that drew it. Values never drawn are absent.
        expected: Value -> contests expected in as many fair draws. Every possible value is here.
        test: Chi-square test of one against the other, over groups of values.
    """

    observed: dict[int, int]
    expected: dict[int, float]
    test: stats.TestResult


@dataclass(frozen=True)
class Fairness:
    """Whether the past draws look like draws of a fair machine.

    It describes the contests already drawn and says nothing about the next one.

    Attributes:
        frequency_counts: Contests each ball came out in, ball 1 first.
        frequency_expected: Contests a fair draw expects each ball to come out in.
        frequency_sd: Standard deviation of one ball's count in a fair draw.
        tests: Test name (`frequency`, `odd`, `sum`, `runs`) -> its result.
        adjusted: Test name -> its p-value after Holm's correction for the four tests.
        distributions: `odd`, `sum` and `runs` -> the counts behind each test.
    """

    frequency_counts: list[int]
    frequency_expected: float
    frequency_sd: float
    tests: dict[str, stats.TestResult]
    adjusted: dict[str, float]
    distributions: dict[str, Distribution]


@dataclass(frozen=True)
class TierWinners:
    """Winners of one prize tier against the number the odds give.

    Attributes:
        tier: Hits, from 11 to 15.
        probability: Chance that a simple bet has exactly that many hits.
        observed: Winning bets the source reports, over the contests with money data.
        expected: Simple-bet equivalents sold in those contests times `probability`.
    """

    tier: int
    probability: float
    observed: int
    expected: float


@dataclass(frozen=True)
class TierValue:
    """What one prize tier paid, over the contests at the current bet price.

    Attributes:
        tier: Hits, from 11 to 15.
        probability: Chance that a simple bet has exactly that many hits.
        average_prize: Money paid in the tier over its winners, BRL; 0 when it had none.
        per_bet: Money paid in the tier over the simple-bet equivalents sold, BRL.
        winners: Winning bets in the tier.
        expected_winners: Simple-bet equivalents sold times `probability`.
    """

    tier: int
    probability: float
    average_prize: float
    per_bet: float
    winners: int
    expected_winners: float


@dataclass(frozen=True)
class Money:
    """Sales and prizes, over the contests with money data.

    A simple-bet equivalent is the money collected over the price of the minimum bet, since the
    source does not say how many bets were made.

    Attributes:
        first_contest: First contest with money data.
        first_date: Its draw date.
        contests: Contests with money data.
        bets: Simple-bet equivalents sold in them.
        winners: Winners of each tier against the odds, from 15 hits to 11.
        payout_by_year: Year -> percentage (0-100) of the money collected paid as prizes.
        partial_years: Years the data covers only in part: the last one always, and the first
            when the money data starts after its first contest.
        payout_total: The same percentage over every contest with money data.
        price: Current price of the minimum bet, BRL.
        price_since: First contest with money data at that price.
        price_contests: Contests with money data at that price.
        value: What each tier paid at that price, from 15 hits to 11.
        expected_value: Prizes paid per simple-bet equivalent at that price, BRL: the sum of the
            tiers' `per_bet`. It is an average of what happened, over winners and losers.
    """

    first_contest: int
    first_date: date
    contests: int
    bets: float
    winners: list[TierWinners]
    payout_by_year: dict[int, float]
    partial_years: list[int]
    payout_total: float
    price: float
    price_since: int
    price_contests: int
    value: list[TierValue]
    expected_value: float


@dataclass(frozen=True)
class Similarity:
    """Pairs of contests that drew almost the same balls, against what chance gives.

    Attributes:
        observed: Balls in common (13, 14, 15) -> pairs of contests.
        expected: Balls in common -> pairs expected if every draw is fair.
        pairs: Pairs of contests compared: all of them.
        chance_of_no_identical: Probability (0-1) that no pair repeats all 15 balls, by the
            Poisson approximation.
        examples: The latest pairs sharing exactly 14 balls, newest first, at most EXAMPLE_PAIRS.
    """

    observed: dict[int, int]
    expected: dict[int, float]
    pairs: int
    chance_of_no_identical: float
    examples: list[SimilarPair]


@dataclass(frozen=True)
class Report:
    """Every number the report shows, not yet formatted.

    Attributes:
        contests: Contests in the data.
        first: The first of them.
        last: The latest of them.
        odds: Tier (hits) -> x in "1 in x", the odds of a simple bet.
        any_prize_odds: The same x for 11 or more hits.
        fairness: The tests of the draws.
        money: Sales, prizes and what a bet returned.
        similarity: Pairs of contests with almost the same balls.
    """

    contests: int
    first: Contest
    last: Contest
    odds: dict[int, float]
    any_prize_odds: float
    fairness: Fairness
    money: Money
    similarity: Similarity


def analyze(data: GoldData) -> Report:
    """Compute every number of the report.

    Args:
        data: The gold data, with at least one contest with money data at the current bet price.

    Returns:
        The numbers, which depend only on `data`.
    """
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
    """Test whether the contests look like fair draws, in four ways.

    The tests are chi-square: how often each ball came out (`stats.ball_frequency_test`), and the
    number of odd balls, the sum of the balls and the number of runs against their exact
    distributions. The p-values are adjusted together with Holm's correction, since the more tests
    are made, the likelier it is that one looks significant by chance.

    Args:
        contests: The contests to test, in any order.

    Returns:
        The counts, the tests and their adjusted p-values.
    """
    n = len(contests)
    counts = [0] * stats.BALLS
    for contest in contests:
        for ball in contest.balls:
            counts[ball - 1] += 1
    p = stats.DRAWN / stats.BALLS

    def distribution(values: list[int], pmf: dict[int, float], grouped: bool) -> Distribution:
        """Test one property of the draw against its exact distribution.

        Args:
            values: The property's value in each contest.
            pmf: Value -> its probability in a fair draw.
            grouped: Whether to split the values into SUM_GROUPS ranges of about equal probability,
                for a property with many values. Otherwise only the rare values are pooled.
        """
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
    """Compare sales, winners and prizes.

    Contests with no money collected (the source has 0 before contest 429) are left out.

    Args:
        contests: Every contest, in contest order. The bet price of the last one is the current
            price, and at least one contest at that price must have money data.

    Returns:
        The totals, per tier, per year and at the current price.
    """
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
    """Compare the similar contests found with the number chance gives.

    Args:
        contests: Number of contests, all compared with each other.
        pairs: The pairs sharing 13 or more balls, from the oldest to the latest.

    Returns:
        The observed and expected pairs, and the latest examples.
    """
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
    """Draw date of the latest contest, up to which the report describes the data."""
    return report.last.draw_date
