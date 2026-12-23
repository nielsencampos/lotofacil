"""The report's charts, drawn with matplotlib as SVG to inline in the page.

One data series per chart, in the accent color; the value a fair draw would give is the reference,
drawn in the muted text color as a line or markers and named in the legend. Each chart also has a
table view in the page. The SVG is made reproducible (fixed ids, no date) so the committed report
only changes when the data does.
"""

from __future__ import annotations

import io
from collections.abc import Mapping, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator

from lotofacil.report import formatting as fmt
from lotofacil.report.analysis import Distribution

ACCENT = "#fca311"
REFERENCE = "#a9b4c8"
TEXT = "#f5f3ee"
MUTED = "#a9b4c8"
GRID = "#2b3a5c"
PANEL = "#14213d"

plt.rcParams.update(
    {
        "svg.hashsalt": "lotofacil",
        "svg.fonttype": "none",
        # Bundled with matplotlib, so text is measured the same on every machine and the SVG
        # (laid out with those measures) is identical locally and in CI.
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "text.color": TEXT,
        "axes.labelcolor": MUTED,
        "axes.edgecolor": GRID,
        "axes.facecolor": PANEL,
        "figure.facecolor": PANEL,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": False,
        "legend.labelcolor": TEXT,
    }
)


def figure(width: float = 7.2, height: float = 3.2):
    """Start a chart with the report's horizontal grid behind the data.

    Args:
        width: Width in inches.
        height: Height in inches.

    Returns:
        The matplotlib figure and its axes. `to_svg` closes the figure.
    """
    fig, ax = plt.subplots(figsize=(width, height))
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    return fig, ax


def to_svg(fig) -> str:
    """Write a figure as SVG to inline in HTML, and close it.

    Args:
        fig: The matplotlib figure, from `figure`.

    Returns:
        The `<svg>` element, without the XML prolog and with no date, so the same data always gives
        the same text.
    """
    buffer = io.StringIO()
    fig.savefig(buffer, format="svg", bbox_inches="tight", metadata={"Date": None, "Creator": None})
    plt.close(fig)
    svg = buffer.getvalue()
    return svg[svg.index("<svg") :]  # drop the XML prolog and doctype, it goes inline


def thousands(lang: str, decimals: int = 0) -> FuncFormatter:
    """Axis formatter that writes numbers as the language does, with `decimals` decimal places."""
    return FuncFormatter(lambda v, _: fmt.number(v, lang, decimals))


def ball_frequency(
    counts: list[int], expected: float, sd: float, labels: Mapping[str, str], lang: str
) -> str:
    """Draw the times each ball came out, against the count a fair draw expects and its usual range.

    Args:
        counts: Contests each ball came out in, ball 1 first.
        expected: Contests a fair draw expects each ball to come out in.
        sd: Standard deviation of one ball's count. The band shown is two of them to each side.
        labels: The chart's texts: `x`, `y`, `observed`, `expected` and `band`.
        lang: Language of the numbers on the axis.

    Returns:
        The chart as an `<svg>` element.
    """
    fig, ax = figure()
    balls = range(1, len(counts) + 1)
    ax.axhspan(
        expected - 2 * sd, expected + 2 * sd, color=REFERENCE, alpha=0.15, linewidth=0,
        label=labels["band"],
    )  # fmt: skip
    ax.axhline(expected, color=REFERENCE, linewidth=2, label=labels["expected"])
    ax.scatter(balls, counts, s=36, color=ACCENT, zorder=3, label=labels["observed"])
    ax.set_xticks(list(balls))
    ax.set_xlabel(labels["x"])
    ax.set_ylabel(labels["y"])
    ax.yaxis.set_major_formatter(thousands(lang))
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3)
    return to_svg(fig)


def distribution(dist: Distribution, labels: Mapping[str, str], lang: str, group: int = 1) -> str:
    """Draw the share of contests at each value, observed against a fair draw.

    The observed shares are bars and the fair draw is markers, or a line when values are grouped.

    Args:
        dist: Observed and expected contests by value.
        labels: The chart's texts: `x`, `y`, `observed` and `expected`.
        lang: Language of the percentages on the axis.
        group: Neighboring values added up in each bar (the sum of the balls spans 150 of them).
            1 keeps one bar per value.

    Returns:
        The chart as an `<svg>` element.
    """
    total = sum(dist.observed.values())

    def grouped(values: Mapping[int, float]) -> dict[int, float]:
        """Add up each `group` neighboring values, as a percentage of the contests."""
        out: dict[int, float] = {}
        for value, count in values.items():
            key = value - value % group
            out[key] = out.get(key, 0.0) + count
        return {k: 100 * v / total for k, v in sorted(out.items())}

    expected = grouped(dist.expected)
    observed = grouped(dist.observed)
    xs = sorted(set(expected) | set(observed))
    fig, ax = figure()
    width = 0.8 * group
    ax.bar(
        xs,
        [observed.get(x, 0) for x in xs],
        width=width,
        align="edge" if group > 1 else "center",
        color=ACCENT,
        label=labels["observed"],
    )
    centers = [x + group / 2 if group > 1 else x for x in xs]
    if group > 1:
        ax.plot(centers, [expected.get(x, 0) for x in xs], color=REFERENCE, linewidth=2,
                label=labels["expected"])  # fmt: skip
    else:
        ax.scatter(centers, [expected.get(x, 0) for x in xs], s=60, marker="D", color=REFERENCE,
                   zorder=3, label=labels["expected"])  # fmt: skip
        ax.set_xticks(xs)
    ax.set_xlabel(labels["x"])
    ax.set_ylabel(labels["y"])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt.percent(v, lang, 0)))
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2)
    return to_svg(fig)


def payout_by_year(
    values: Mapping[int, float], labels: Mapping[str, str], lang: str, partial: Sequence[int]
) -> str:
    """Draw the share of the money collected that went back as prizes, year by year.

    Args:
        values: Year -> percentage (0-100), in year order.
        labels: The chart's texts: `x` and `y`.
        lang: Language of the percentages on the axis.
        partial: Years of `values` the data covers only in part. They get a hollow marker,
            explained in the text below the chart.

    Returns:
        The chart as an `<svg>` element.
    """
    fig, ax = figure(height=2.8)
    years = list(values)
    ax.plot(years, list(values.values()), color=ACCENT, linewidth=2, marker="o", markersize=5)
    ax.plot(
        list(partial),
        [values[y] for y in partial],
        linestyle="none",
        marker="o",
        markersize=7,
        markerfacecolor=PANEL,
        markeredgecolor=ACCENT,
        markeredgewidth=2,
    )
    ax.set_ylim(0, 100)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_xlabel(labels["x"])
    ax.set_ylabel(labels["y"])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt.percent(v, lang, 0)))
    return to_svg(fig)
