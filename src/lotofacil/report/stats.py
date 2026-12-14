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
    """Chance that a 15-number bet matches exactly k of the 15 balls drawn (hypergeometric)."""
    if not 0 <= k <= DRAWN or DRAWN - k > BALLS - DRAWN:
        return 0.0
    return comb(DRAWN, k) * comb(BALLS - DRAWN, DRAWN - k) / COMBINATIONS


def odds_one_in(k: int) -> float:
    """The same chance written as "1 in x"."""
    return 1 / hits_probability(k)


def any_prize_probability() -> float:
    """Chance of 11 or more hits, any prize tier."""
    return sum(hits_probability(k) for k in TIERS)


def odd_count_pmf() -> dict[int, float]:
    """Distribution of the number of odd balls in a draw (13 odd and 12 even balls)."""
    odd = (BALLS + 1) // 2
    return {
        k: comb(odd, k) * comb(BALLS - odd, DRAWN - k) / COMBINATIONS
        for k in range(DRAWN + 1)
        if comb(odd, k) * comb(BALLS - odd, DRAWN - k)
    }


def sum_pmf() -> dict[int, float]:
    """Distribution of the sum of the 15 balls, counted exactly over every combination."""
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
    """
    gaps = BALLS - DRAWN + 1
    return {
        r: comb(DRAWN - 1, r - 1) * comb(gaps, r) / COMBINATIONS
        for r in range(1, min(DRAWN, gaps) + 1)
    }


def count_runs(balls: Iterable[int]) -> int:
    """Number of blocks of consecutive numbers: [1, 2, 3, 7, 9, 10] has 3."""
    ordered = sorted(balls)
    return sum(1 for i, ball in enumerate(ordered) if i == 0 or ball != ordered[i - 1] + 1)


@dataclass(frozen=True)
class Bin:
    """A group of adjacent values, its observed count and its expected count."""

    low: int
    high: int
    observed: int
    expected: float


@dataclass(frozen=True)
class TestResult:
    """A chi-square goodness-of-fit test."""

    statistic: float
    df: int
    p_value: float
    bins: tuple[Bin, ...] = ()


def pool_bins(
    observed: dict[int, int], pmf: dict[int, float], total: int, min_expected: float = 5.0
) -> list[Bin]:
    """Adjacent values merged until every group expects at least min_expected draws.

    The chi-square approximation needs it; the rare values at the tails are pooled together.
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
    """Values grouped into about `groups` ranges of equal probability (for wide distributions)."""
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
    """Pearson's chi-square of observed against expected counts, df = groups - 1."""
    statistic = sum((b.observed - b.expected) ** 2 / b.expected for b in bins)
    df = len(bins) - 1
    return TestResult(statistic, df, chi2_sf(statistic, df), tuple(bins))


def ball_frequency_test(counts: Sequence[int], draws: int) -> TestResult:
    """Whether every ball comes out equally often.

    Pearson's formula assumes independent counts, but the 15 balls of a draw are taken without
    replacement, so the counts are tied: each one has variance draws * n(m-n)/(m(m-1)) once the
    fixed total is accounted for. Scaled by that, the sum of squares follows a chi-square with
    24 degrees of freedom. Pearson's formula unscaled would come out 2.4 times too small and make
    any machine look suspiciously fair.
    """
    m, n = BALLS, DRAWN
    expected = draws * n / m
    variance = draws * n * (m - n) / (m * (m - 1))
    statistic = sum((c - expected) ** 2 for c in counts) / variance
    df = m - 1
    bins = tuple(Bin(i + 1, i + 1, c, expected) for i, c in enumerate(counts))
    return TestResult(statistic, df, chi2_sf(statistic, df), bins)


def holm(p_values: Sequence[float]) -> list[float]:
    """Holm-Bonferroni adjusted p-values, in the order given."""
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

    Any two draws share k balls with the same chance a bet has of k hits.
    """
    return contests * (contests - 1) / 2 * hits_probability(shared)
