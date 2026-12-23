"""The statistics behind the report: exact distributions of a fair draw and goodness-of-fit tests.

Everything here is a pure function of numbers, with no database and no I/O, so it can be tested
on its own. A draw is 15 balls taken from 25 without replacement, every combination equally
likely; the tests ask whether the observed draws look like that. None of it says anything about
the next draw.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import comb, erfc, exp, lgamma, log, sqrt

BALLS = 25
DRAWN = 15
TIERS = (15, 14, 13, 12, 11)
COMBINATIONS = comb(BALLS, DRAWN)


def hits_probability(k: int) -> float:
    """Chance that a 15-number bet matches exactly k of the 15 balls drawn (hypergeometric).

    P(k) = C(15, k) * C(10, 15 - k) / C(25, 15).

    Args:
        k: Number of hits.

    Returns:
        The probability (0-1). It is 0 for an impossible k: a bet always has from 5 to 15 hits,
        since only 10 balls are not drawn.
    """
    if not 0 <= k <= DRAWN or DRAWN - k > BALLS - DRAWN:
        return 0.0
    return comb(DRAWN, k) * comb(BALLS - DRAWN, DRAWN - k) / COMBINATIONS


def odds_one_in(k: int) -> float:
    """Write the chance of exactly k hits as the x of "1 in x".

    Args:
        k: Number of hits, from 5 to 15.

    Returns:
        1 / P(k).

    Raises:
        ZeroDivisionError: k hits are impossible.
    """
    return 1 / hits_probability(k)


def any_prize_probability() -> float:
    """Chance (0-1) that a 15-number bet has 11 or more hits, any prize tier."""
    return sum(hits_probability(k) for k in TIERS)


def odd_count_pmf() -> dict[int, float]:
    """Distribution of the number of odd balls in a draw (13 odd and 12 even balls).

    Hypergeometric: P(k) = C(13, k) * C(12, 15 - k) / C(25, 15).

    Returns:
        Number of odd balls -> its probability, for the possible values only (3 to 13).
    """
    odd = (BALLS + 1) // 2
    return {
        k: comb(odd, k) * comb(BALLS - odd, DRAWN - k) / COMBINATIONS
        for k in range(DRAWN + 1)
        if comb(odd, k) * comb(BALLS - odd, DRAWN - k)
    }


def sum_pmf() -> dict[int, float]:
    """Distribution of the sum of the 15 balls, counted exactly over every combination.

    Returns:
        Sum -> its probability, from 120 (balls 1 to 15) to 270 (balls 11 to 25).
    """
    # ways[c][s]: subsets of c balls summing to s, built one ball at a time.
    ways = [dict[int, int]() for _ in range(DRAWN + 1)]
    ways[0][0] = 1
    for ball in range(1, BALLS + 1):
        for count in range(min(ball, DRAWN), 0, -1):
            for total, n in ways[count - 1].items():
                ways[count][total + ball] = ways[count].get(total + ball, 0) + n
    return {s: n / COMBINATIONS for s, n in sorted(ways[DRAWN].items())}


def runs_pmf() -> dict[int, float]:
    """Distribution of the number of runs (blocks of consecutive balls) in a sorted draw.

    Splitting 15 balls into r blocks can be done in C(14, r-1) ways, and the r blocks go into
    the 11 gaps around the 10 balls not drawn in C(11, r) ways.

    Returns:
        Number of runs -> its probability, from 1 to 11.
    """
    gaps = BALLS - DRAWN + 1
    return {
        r: comb(DRAWN - 1, r - 1) * comb(gaps, r) / COMBINATIONS
        for r in range(1, min(DRAWN, gaps) + 1)
    }


def count_runs(balls: Iterable[int]) -> int:
    """Count the blocks of consecutive numbers in a draw: [1, 2, 3, 7, 9, 10] has 3.

    Args:
        balls: Different ball numbers, in any order.

    Returns:
        The number of blocks. A ball with no neighbor is a block of one.
    """
    ordered = sorted(balls)
    return sum(1 for i, ball in enumerate(ordered) if i == 0 or ball != ordered[i - 1] + 1)


@dataclass(frozen=True)
class Bin:
    """A group of adjacent values, its observed count and its expected count.

    Attributes:
        low: Lowest value of the group.
        high: Highest value of the group, inclusive.
        observed: Draws whose value is in the group.
        expected: Draws expected in the group if the draws are fair.
    """

    low: int
    high: int
    observed: int
    expected: float


@dataclass(frozen=True)
class TestResult:
    """A chi-square goodness-of-fit test.

    Attributes:
        statistic: The chi-square statistic: 0 is a perfect fit.
        df: Degrees of freedom.
        p_value: Chance (0-1) that fair draws give a statistic at least this large, not yet
            corrected for the number of tests.
        bins: The groups the statistic was computed over.
    """

    statistic: float
    df: int
    p_value: float
    bins: tuple[Bin, ...] = ()


def pool_bins(
    observed: dict[int, int], pmf: dict[int, float], total: int, min_expected: float = 5.0
) -> list[Bin]:
    """Merge adjacent values until every group expects at least min_expected draws.

    The chi-square approximation needs it; the rare values at the tails are pooled together.

    Args:
        observed: Value -> draws that had it.
        pmf: Value -> its probability in a fair draw.
        total: Number of draws.
        min_expected: Fewest expected draws a group may have. 5 is the usual rule of thumb.

    Returns:
        The groups in order, covering every value. What is left at the upper end joins the last
        group, and too few draws give a single group, below min_expected.
    """
    values = sorted(set(pmf) | set(observed))
    bins: list[Bin] = []
    low, obs, exp = values[0], 0, 0.0
    for value in values:
        obs += observed.get(value, 0)
        exp += pmf.get(value, 0.0) * total
        if exp >= min_expected:
            bins.append(Bin(low, value, obs, exp))
            low, obs, exp = value + 1, 0, 0.0
    if exp or obs:
        if bins:
            last = bins.pop()
            bins.append(Bin(last.low, values[-1], last.observed + obs, last.expected + exp))
        else:
            bins.append(Bin(low, values[-1], obs, exp))
    return bins


def quantile_bins(
    observed: dict[int, int], pmf: dict[int, float], total: int, groups: int
) -> list[Bin]:
    """Group values into ranges of about equal probability, for wide distributions.

    The ranges depend only on the theoretical distribution, never on the draws observed, as the
    chi-square test needs.

    Args:
        observed: Value -> draws that had it.
        pmf: Value -> its probability in a fair draw.
        total: Number of draws.
        groups: Number of ranges wanted. A distribution with few values can give fewer.

    Returns:
        The groups in order, covering every value.
    """
    bins: list[Bin] = []
    values = sorted(set(pmf) | set(observed))
    low, obs, exp, cumulative = values[0], 0, 0.0, 0.0
    for value in values:
        p = pmf.get(value, 0.0)
        cumulative += p
        obs += observed.get(value, 0)
        exp += p * total
        if cumulative >= (len(bins) + 1) / groups - 1e-12 and len(bins) < groups - 1:
            bins.append(Bin(low, value, obs, exp))
            low, obs, exp = value + 1, 0, 0.0
    bins.append(Bin(low, values[-1], obs, exp))
    return bins


def chi2_sf(x: float, df: int) -> float:
    """P(X >= x) for X chi-square with an integer number of degrees of freedom.

    Exact closed forms, summed in log space so large statistics do not overflow: for even df,
    exp(-x/2) * sum of (x/2)^i / i! for i < df/2 (a Poisson tail); for odd df,
    erfc(sqrt(x/2)) plus exp(-x/2) * sum of (x/2)^(i - 1/2) / Gamma(i + 1/2) for 1 <= i < df/2.

    Args:
        x: The statistic. 0 or less gives 1.
        df: Degrees of freedom, a positive integer.

    Returns:
        The probability (0-1): the test's p-value.

    Raises:
        ValueError: df is not a positive integer.
    """
    if df < 1 or df != int(df):
        raise ValueError(f"df must be a positive integer, got {df}")
    if x <= 0:
        return 1.0
    half = x / 2
    if df % 2 == 0:
        total = sum(exp(-half + i * log(half) - lgamma(i + 1)) for i in range(df // 2))
    else:
        total = erfc(sqrt(half)) + sum(
            exp(-half + (i - 0.5) * log(half) - lgamma(i + 0.5)) for i in range(1, df // 2 + 1)
        )
    return min(1.0, total)


def chi_square(bins: Sequence[Bin]) -> TestResult:
    """Pearson's chi-square of observed against expected counts, df = groups - 1.

    The statistic is the sum of (observed - expected)^2 / expected. It follows a chi-square
    distribution only approximately, when the draws are independent and no group expects too few
    (see `pool_bins`).

    Args:
        bins: The groups, at least two, each with a positive expected count.

    Returns:
        The test, with the groups it used.

    Raises:
        ValueError: There are fewer than two groups.
    """
    statistic = sum((b.observed - b.expected) ** 2 / b.expected for b in bins)
    df = len(bins) - 1
    return TestResult(statistic, df, chi2_sf(statistic, df), tuple(bins))


def ball_frequency_test(counts: Sequence[int], draws: int) -> TestResult:
    """Test whether every ball comes out equally often.

    Pearson's formula assumes independent counts, but the 15 balls of a draw are taken without
    replacement, so the counts are tied: each one has variance draws * n(m-n)/(m(m-1)) once the
    fixed total is accounted for (m = 25 balls, n = 15 drawn). Scaled by that, the sum of squares
    follows a chi-square with 24 degrees of freedom. Pearson's formula unscaled would come out 2.4
    times too small and make any machine look suspiciously fair.

    Args:
        counts: Draws each ball came out in, ball 1 first.
        draws: Number of draws, at least one.

    Returns:
        The test, with one group per ball. A small p-value describes the past counts; it makes no
        ball more or less likely in the next draw.
    """
    m, n = BALLS, DRAWN
    expected = draws * n / m
    variance = draws * n * (m - n) / (m * (m - 1))
    statistic = sum((c - expected) ** 2 for c in counts) / variance
    df = m - 1
    bins = tuple(Bin(i + 1, i + 1, c, expected) for i, c in enumerate(counts))
    return TestResult(statistic, df, chi2_sf(statistic, df), bins)


def holm(p_values: Sequence[float]) -> list[float]:
    """Adjust p-values for the number of tests made (Holm-Bonferroni).

    The i-th smallest of m p-values is multiplied by m - i + 1, capped at 1 and never below the one
    before it. Rejecting the tests whose adjusted value is below a level keeps the chance of any
    false alarm under that level, whether or not the tests are independent.

    Args:
        p_values: The raw p-values (0-1) of every test made.

    Returns:
        The adjusted p-values, in the order given.
    """
    m = len(p_values)
    order = sorted(range(m), key=lambda i: p_values[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted


def expected_similar_pairs(contests: int, shared: int) -> float:
    """Expected pairs of contests with exactly `shared` balls in common, if draws are fair.

    Any two draws share k balls with the same chance a bet has of k hits, so it is
    C(contests, 2) * P(shared). The pairs are not independent, but an average does not need that.

    Args:
        contests: Number of contests, all compared with each other.
        shared: Balls in common, from 5 to 15.

    Returns:
        The expected number of pairs.
    """
    return contests * (contests - 1) / 2 * hits_probability(shared)
