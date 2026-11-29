"""The backtest: the facts-only scorer on the labelled tickets, and the escalation line it earns.

Every ticket goes through redflag's own facts, facts-only scorer and decision rule, and each line
from 1 to 5 is compared with the labels: high-effort tickets caught and missed, needless
escalations, alerts per 100 tickets, and the cost from the plan's rule (``shared.py``). The line is
chosen by that rule, never by eye. No API key and no network: anyone can reproduce the numbers.

    python eval/backtest.py            # prints the table; writes eval/results/backtest.json
    python eval/backtest.py --chart    # also draws docs/images/escalation-line.png

With ``--tickets`` and ``--labels`` it measures your own labelled tickets instead, and writes only
when ``--out`` says where.
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from shared import (
    LABELS,
    RESULTS,
    ROOT,
    TICKETS,
    Row,
    load_labels,
    report,
    score_all,
    table,
    write_json,
)

from redflag.jsonfile import read_tickets
from redflag.model import FactsOnlyScorer

OUT = RESULTS / "backtest.json"
CHART = ROOT / "docs" / "images" / "escalation-line.png"
CHART_DARK = ROOT / "docs" / "images" / "escalation-line-dark.png"


def run(tickets: Path = TICKETS, labels: Path = LABELS) -> dict[str, Any]:
    """The facts-only scorer measured on a labelled file: the report that backtest.json holds."""
    scorer = FactsOnlyScorer()
    scored = score_all(read_tickets(tickets), scorer)
    return {
        "measured_on": datetime.now(UTC).date().isoformat(),
        "scorer": scorer.name,
        **report(scored, load_labels(labels)),
    }


def rows_from(result: dict[str, Any]) -> list[Row]:
    """The sweep back from a report, for the chart and the summary."""
    tickets = result["tickets"]
    return [
        Row(r["line"], r["caught"], r["missed"], r["needless"], r["alerts"], tickets)
        for r in result["lines"]
    ]


def summary(result: dict[str, Any]) -> list[str]:
    rows = rows_from(result)
    high, quiet = result["high_effort"], result["not_high_effort"]
    chosen = result["chosen"]
    at = next(row for row in rows if row.line == chosen["line"])
    lines = [
        f"{result['scorer']} on {result['tickets']} tickets: {high} high effort, {quiet} not, "
        f"{result['no_label']} with no history to judge",
        "",
        *table(rows, high, quiet),
        "",
        f"chosen line {chosen['line']}: {chosen['how']}.",
        f"  caught {at.caught} of {high} high-effort tickets, missed {at.missed}; "
        f"{at.needless} needless escalations; {at.alerts_per_100:.0f} alerts per 100 tickets",
    ]
    for item in result["needs_a_human"]:
        handled = "handed to a person" if item["handled"] else f"NOT handled: {item['verdict']}"
        lines.append(f"  ticket {item['id']} (no history): {handled}")
    lines += ["", "by topic at the chosen line:"]
    for t in result["by_topic"]:
        lines.append(
            f"  {t['topic']:<9} {t['tickets']:>3} tickets, caught {t['caught']} of "
            f"{t['high_effort']}, {t['needless']} needless"
        )
    lines += ["", "the tricky cases at the chosen line:"]
    for name, case in result["cases"].items():
        lines.append(f"  {name}: {case['right']} of {len(case['tickets'])} right")
        for e in case["tickets"]:
            mark = "right" if e["right"] else "WRONG"
            lines.append(
                f"    {e['id']}  effort {e['effort']}  {e['verdict']:<11}  {mark}  {e['subject']}"
            )
    return lines


# Chart tokens, light and dark, each validated against its own surface with the dataviz palette
# validator: categorical slots 1 to 3 for the three counts, and ink on gray for the cost, so no
# hue means two things. Orange and aqua are under 3:1 on white, so the chosen line's values are
# printed on the chart and the README carries the full table.
THEMES: dict[str, dict[str, str]] = {
    "light": {
        "surface": "#ffffff",
        "ink": "#191919",
        "muted": "#666666",
        "grid": "#e7e7e7",
        "axis": "#c2c2c2",
        "band": "#f2f2f2",
        "caught": "#257de0",
        "missed": "#f47230",
        "needless": "#00b894",
        "context": "#c2c2c2",
    },
    "dark": {
        "surface": "#191919",
        "ink": "#efefef",
        "muted": "#9c9c9c",
        "grid": "#303030",
        "axis": "#474747",
        "band": "#242424",
        "caught": "#338ced",
        "missed": "#e76624",
        "needless": "#00a888",
        "context": "#5a5a5a",
    },
}
BAR_PX = 22  # under the 24px cap
GAP_PX = 2  # the surface gap between touching bars
ROUND_PX = 4  # the rounded data-end


def chart(result: dict[str, Any], out: Path = CHART, theme: str = "light") -> Path:
    """Caught, missed and needless alerts by line, and the cost, with the chosen line marked."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.axes import Axes
    from matplotlib.patches import FancyBboxPatch, Rectangle

    colors = THEMES[theme]
    plt.rcParams["font.family"] = ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
    rows = rows_from(result)
    chosen = result["chosen"]["line"]
    high, quiet = result["high_effort"], result["not_high_effort"]
    dpi = 150
    figure, (counts, costs) = plt.subplots(
        1,
        2,
        figsize=(9.6, 4.6),
        dpi=dpi,
        facecolor=colors["surface"],
        gridspec_kw={"width_ratios": [1.9, 1], "wspace": 0.22},
    )
    figure.subplots_adjust(left=0.07, right=0.985, top=0.72, bottom=0.17)

    def frame(axes: Axes, top: float, title: str) -> None:
        axes.set_facecolor(colors["surface"])
        axes.set_xlim(0.45, 5.55)
        axes.set_ylim(0, top)
        axes.set_xticks([1, 2, 3, 4, 5])
        axes.set_xticklabels([f"{n}\nchosen" if n == chosen else str(n) for n in range(1, 6)])
        axes.tick_params(colors=colors["muted"], labelsize=9, length=0, pad=6)
        for label in axes.get_xticklabels():
            if label.get_text().startswith(str(chosen)):
                label.set_fontweight("bold")
                label.set_color(colors["ink"])
        axes.spines[["top", "right", "left"]].set_visible(False)
        axes.spines["bottom"].set_color(colors["axis"])
        axes.spines["bottom"].set_linewidth(1)
        axes.grid(axis="y", color=colors["grid"], linewidth=0.8)
        axes.set_axisbelow(True)
        axes.set_xlabel("escalation line", fontsize=9)
        axes.xaxis.label.set_color(colors["muted"])
        axes.set_title(title, loc="left", fontsize=10, color=colors["ink"], pad=10)
        axes.axvspan(chosen - 0.42, chosen + 0.42, color=colors["band"], zorder=0, lw=0)

    def column(axes: Axes, x: float, height: float, color: str) -> None:
        """A bar with a 4px rounded top, square at the baseline. A zero draws nothing."""
        if height <= 0:
            return
        figure.canvas.draw()
        box = axes.get_window_extent()
        x_per_px = (axes.get_xlim()[1] - axes.get_xlim()[0]) / box.width
        y_per_px = (axes.get_ylim()[1] - axes.get_ylim()[0]) / box.height
        width = BAR_PX * x_per_px
        rounding = min(ROUND_PX * x_per_px, width / 2)
        aspect = y_per_px / x_per_px
        left = x - width / 2
        axes.add_patch(
            FancyBboxPatch(
                (left, 0),
                width,
                height,
                boxstyle=f"round,pad=0,rounding_size={rounding}",
                mutation_aspect=aspect,
                facecolor=color,
                edgecolor="none",
                zorder=2,
            )
        )
        # Square the bottom corners: the bar grows from the baseline.
        base = min(height, rounding * aspect)
        axes.add_patch(Rectangle((left, 0), width, base, facecolor=color, lw=0, zorder=2))

    frame(counts, 80, "What each line does, in tickets")
    figure.canvas.draw()
    box = counts.get_window_extent()
    step = (BAR_PX + GAP_PX) * (counts.get_xlim()[1] - counts.get_xlim()[0]) / box.width
    series = (
        ("caught", f"high-effort tickets caught (of {high})"),
        ("missed", f"high-effort tickets missed (of {high})"),
        ("needless", f"needless escalations (of {quiet})"),
    )
    for offset, (name, _) in zip((-1, 0, 1), series, strict=True):
        for row in rows:
            value = getattr(row, name)
            column(counts, row.line + offset * step, value, colors[name])
            if row.line == chosen:
                counts.annotate(
                    str(value),
                    (row.line + offset * step, value),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=8.5,
                    color=colors["ink"],
                )
    handles = [Rectangle((0, 0), 1, 1, facecolor=colors[name], lw=0) for name, _ in series]
    figure.legend(
        handles,
        [label for _, label in series],
        loc="upper left",
        bbox_to_anchor=(0.062, 0.875),
        ncol=3,
        frameon=False,
        fontsize=8.5,
        labelcolor=colors["ink"],
        handlelength=0.9,
        handleheight=0.9,
        columnspacing=1.4,
        borderaxespad=0,
    )

    top_cost = max(row.cost for row in rows)
    frame(costs, top_cost * 1.15, "Cost: 3 per miss, 1 per needless alert")
    for row in rows:
        best = row.line == chosen
        column(costs, row.line, row.cost, colors["ink"] if best else colors["context"])
        if best:
            costs.annotate(
                f"{row.cost}, the lowest",
                (row.line, row.cost),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8.5,
                fontweight="bold",
                color=colors["ink"],
            )

    figure.text(
        0.07,
        0.955,
        f"The escalation line for the facts-only scorer: {result['tickets']} labelled tickets",
        fontsize=12,
        fontweight="bold",
        color=colors["ink"],
    )
    figure.text(
        0.07,
        0.915,
        "A ticket escalates when its effort score is at or above the line. "
        f"Line {chosen} has the lowest cost by the rule fixed before any scoring.",
        fontsize=9,
        color=colors["muted"],
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(out, facecolor=colors["surface"])
    plt.close(figure)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--tickets", type=Path, default=TICKETS)
    parser.add_argument("--labels", type=Path, default=LABELS)
    parser.add_argument("--out", type=Path, help="where to write the JSON report")
    parser.add_argument("--chart", action="store_true", help=f"draw {CHART.relative_to(ROOT)}")
    args = parser.parse_args(argv)

    result = run(args.tickets, args.labels)
    print("\n".join(summary(result)))
    demo = args.tickets == TICKETS and args.labels == LABELS
    out = args.out or (OUT if demo else None)
    if out is not None:
        print(f"\nwrote {write_json(out, result)}")
    if args.chart:
        print(f"wrote {chart(result)}")
        print(f"wrote {chart(result, CHART_DARK, theme='dark')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
