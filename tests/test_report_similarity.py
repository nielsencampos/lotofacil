"""The report's sentence on identical draws, with and without a pair sharing all 15 balls."""

from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from lotofacil.report import stats
from lotofacil.report.analysis import analyze
from lotofacil.report.build import LANGUAGES, render
from lotofacil.report.data import Contest, GoldData, SimilarPair

BALLS = tuple(range(1, 16))
NONE_YET = {
    "en": "no two contests have repeated all 15 balls",
    "pt-BR": "nenhum par de concursos repetiu as 15 dezenas",
    "es-419": "ningún par de concursos repitió los 15 números",
}
# Two identical pairs among 300 made-up contests, against 300 * 299 / 2 / C(25, 15) = 0.01.
SOME = {
    "en": "that have repeated all 15 balls so far is 2;"
    " a fair draw would produce about 0.0 by chance.",
    "pt-BR": "que repetiram as 15 dezenas é 2; um sorteio justo produziria cerca de 0,0 por acaso.",
    "es-419": "que repitieron los 15 números es 2;"
    " un sorteo justo produciría alrededor de 0.0 por azar.",
}


def report_with(identical: int) -> dict[str, str]:
    """Each language's page for made-up contests with that many identical pairs."""
    rng = random.Random(1)
    start = date(2020, 1, 1)
    contests = [
        Contest(
            number=i + 1,
            draw_date=start + timedelta(days=i),
            next_draw_date=start + timedelta(days=i + 1),
            balls=tuple(sorted(rng.sample(range(1, 26), 15))),
            winners=dict.fromkeys(stats.TIERS, 1),
            prizes=dict.fromkeys(stats.TIERS, 10.0),
            collected=300.0,
            bet_price=3.0,
        )
        for i in range(300)
    ]
    pairs = [SimilarPair(2 * i + 1, start, 2 * i + 2, start, 15, BALLS) for i in range(identical)]
    pages = render(analyze(GoldData(contests, pairs)))
    return {lang: " ".join(pages[path].split()) for lang, path in LANGUAGES.items()}


@pytest.mark.parametrize(
    ("identical", "said", "unsaid"), [(0, NONE_YET, SOME), (2, SOME, NONE_YET)]
)
def test_identical_draws_sentence_follows_the_data(identical, said, unsaid):
    for lang, page in report_with(identical).items():
        assert said[lang] in page
        assert unsaid[lang] not in page
