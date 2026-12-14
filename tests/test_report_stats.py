"""Tests for the report's statistics: exact distributions against brute force, and the tests."""

from __future__ import annotations

import random
from itertools import combinations
from math import comb, isclose

import pytest

from lotofacil.report import stats


def test_odds_match_the_published_ones():
    assert stats.COMBINATIONS == 3_268_760
    assert stats.odds_one_in(15) == pytest.approx(3_268_760)
    assert stats.odds_one_in(14) == pytest.approx(21_791.73, rel=1e-6)
    assert stats.odds_one_in(13) == pytest.approx(691.80, rel=1e-5)
    assert stats.odds_one_in(12) == pytest.approx(59.87, rel=1e-4)
    assert stats.odds_one_in(11) == pytest.approx(11.40, rel=1e-3)
    assert 1 / stats.any_prize_probability() == pytest.approx(9.44, rel=1e-3)


def test_hits_distribution_sums_to_one():
    assert sum(stats.hits_probability(k) for k in range(16)) == pytest.approx(1)
    assert stats.hits_probability(4) == 0  # two draws always share at least 5 balls


@pytest.mark.parametrize("pmf", [stats.odd_count_pmf, stats.sum_pmf, stats.runs_pmf])
def test_distributions_sum_to_one(pmf):
    assert sum(pmf().values()) == pytest.approx(1)


def small_lottery(monkeypatch, balls: int, drawn: int):
    monkeypatch.setattr(stats, "BALLS", balls)
    monkeypatch.setattr(stats, "DRAWN", drawn)
    monkeypatch.setattr(stats, "COMBINATIONS", comb(balls, drawn))
    return list(combinations(range(1, balls + 1), drawn))


def test_exact_distributions_match_brute_force(monkeypatch):
    # The same formulas on a lottery small enough to list every draw: 6 of 11.
    draws = small_lottery(monkeypatch, 11, 6)
    total = len(draws)

    def tally(f):
        counts: dict[int, int] = {}
        for draw in draws:
            counts[f(draw)] = counts.get(f(draw), 0) + 1
        return {k: v / total for k, v in counts.items()}

    for got, want in [
        (stats.odd_count_pmf(), tally(lambda d: sum(b % 2 for b in d))),
        (stats.sum_pmf(), tally(sum)),
        (stats.runs_pmf(), tally(stats.count_runs)),
    ]:
        assert set(want) <= set(got)
        for k, p in got.items():
            assert isclose(p, want.get(k, 0.0), abs_tol=1e-12)


def test_count_runs():
    assert stats.count_runs([1, 2, 3, 7, 9, 10]) == 3
    assert stats.count_runs(range(1, 16)) == 1
    assert stats.count_runs([10, 1, 3]) == 3


def test_pool_bins_keeps_totals_and_minimum():
    pmf = stats.odd_count_pmf()
    observed = {7: 10, 8: 12, 3: 1}
    bins = stats.pool_bins(observed, pmf, total=100)
    assert all(b.expected >= 5 for b in bins)
    assert sum(b.observed for b in bins) == 23
    assert sum(b.expected for b in bins) == pytest.approx(100)
    assert bins[0].low == min(pmf) and bins[-1].high == max(pmf)


def test_quantile_bins_are_about_equal():
    pmf = stats.sum_pmf()
    bins = stats.quantile_bins({}, pmf, total=1000, groups=10)
    assert len(bins) == 10
    assert sum(b.expected for b in bins) == pytest.approx(1000)
    assert all(70 < b.expected < 130 for b in bins)


def test_ball_frequency_test_is_calibrated():
    # Under fair draws the statistic has mean df = 24 and about 5% of p-values fall below 0.05.
    rng = random.Random(20260921)
    draws, runs = 400, 400
    statistics, small = [], 0
    for _ in range(runs):
        counts = [0] * 25
        for _ in range(draws):
            for ball in rng.sample(range(25), 15):
                counts[ball] += 1
        result = stats.ball_frequency_test(counts, draws)
        statistics.append(result.statistic)
        small += result.p_value < 0.05
    assert sum(statistics) / runs == pytest.approx(24, rel=0.08)
    assert 0.02 < small / runs < 0.09


def test_ball_frequency_test_flags_a_biased_machine():
    counts = [1200] * 25
    counts[0], counts[1] = 1400, 1000
    assert stats.ball_frequency_test(counts, 2000).p_value < 1e-6


def test_holm():
    assert stats.holm([0.01, 0.04, 0.03, 0.5]) == pytest.approx([0.04, 0.09, 0.09, 0.5])
    assert stats.holm([0.9, 0.8]) == pytest.approx([1.0, 1.0])  # 2 x 0.8 is capped at 1


def test_expected_similar_pairs():
    assert stats.expected_similar_pairs(3852, 15) == pytest.approx(2.27, rel=1e-2)
    assert stats.expected_similar_pairs(3852, 14) == pytest.approx(340.4, rel=1e-3)
    assert stats.expected_similar_pairs(3852, 13) == pytest.approx(10721.3, rel=1e-4)


def test_formatting():
    from datetime import date

    from lotofacil.report import formatting as fmt

    assert fmt.money(1234.5, "pt-BR") == "R$ 1.234,50"
    assert fmt.money(1234.5, "en") == "R$ 1,234.50"
    assert fmt.money(-3.5, "pt-BR") == "-R$ 3,50"
    assert fmt.number(3268760, "pt-BR") == "3.268.760"
    assert fmt.number(21791.7333, "en", 2) == "21,791.73"
    assert fmt.percent(38.68, "pt-BR") == "38,7%"
    assert fmt.day(date(2026, 9, 21), "pt-BR") == "21/09/2026"
    assert fmt.day(date(2026, 9, 21), "en") == "2026-09-21"
    assert fmt.p_value(0.0003, "pt-BR") == "< 0,001"
    assert fmt.p_value(0.2682, "en") == "0.268"
    assert fmt.money(1234.5, "es-419") == "R$ 1,234.50"
    assert fmt.money(-3.5, "es-419") == "-R$ 3.50"
    assert fmt.number(3268760, "es-419") == "3,268,760"
    assert fmt.percent(38.68, "es-419") == "38.7%"
    assert fmt.day(date(2026, 9, 21), "es-419") == "21/09/2026"
    assert fmt.p_value(0.0003, "es-419") == "< 0.001"


# Reference values from scipy.stats.chi2.sf, which the report used before chi2_sf replaced it.
@pytest.mark.parametrize(
    ("x", "df", "expected"),
    [
        (3.841458820694124, 1, 0.05),
        (5.991464547107979, 2, 0.05),
        (36.41502850180731, 24, 0.05),
        (50.0, 24, 0.0014159729740810224),
        (12.0, 7, 0.10055886850835878),
        (0.3, 3, 0.9600284803068776),
    ],
)
def test_chi2_sf_matches_the_reference_values(x, df, expected):
    assert stats.chi2_sf(x, df) == pytest.approx(expected, rel=1e-12)


def test_chi2_sf_edges():
    assert stats.chi2_sf(0.0, 5) == 1.0
    assert stats.chi2_sf(1e4, 24) == 0.0
    with pytest.raises(ValueError):
        stats.chi2_sf(1.0, 0)
