#!/usr/bin/env python3
"""Draws which paper does which step of the idea under question: a row a paper, a column a step, one mark a cell (does it, partly, no).

    python3 coverage_figure.py coverage.csv --out coverage.png --title "Only one paper does all four steps"

The CSV has the columns ``group``, ``paper`` and one column a step, whose header is the step's name; cells are ``yes``, ``partly`` or ``no``. Papers keep the file's order; a
row whose ``paper`` starts with ``*`` is drawn as the reader's own work, apart from the others. Every cell comes from a note that passed ``check_quotes.py``.
"""

import argparse
import csv
import sys
import textwrap
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Wedge

COLOUR, OURS, GREY = "#1f5a93", "#c8651b", "#8a8f96"
MARKS = ("yes", "partly", "no")
RADIUS = 0.13  # data units
ROW, HEADING, GROUP_GAP = 0.4, 0.42, 0.12  # data units: a paper's row, a group's heading, the space before a new group
HEADER_LETTER, HEADER_LETTERS = 0.085, 14  # inches a letter of a step's name takes, and the most letters in a line of it
TITLE_LETTERS, TITLE_LINE = 70, 0.22  # letters in a line of the title, and its height in inches


def mark(ax: plt.Axes, x: float, y: float, value: str, colour: str) -> None:
    """One cell's mark: a full disc, a half disc or an empty ring."""
    if value not in MARKS:
        raise ValueError(f"cell {value!r}: write one of {', '.join(MARKS)}.")
    ax.add_patch(Circle((x, y), RADIUS, facecolor=colour if value == "yes" else "white", edgecolor=colour if value != "no" else GREY, lw=1.6))
    if value == "partly":
        ax.add_patch(Wedge((x, y), RADIUS, 90, 270, facecolor=colour, edgecolor="none"))


def draw(rows: list[dict[str, str]], title: str, out: Path) -> None:
    """The figure of the CSV's rows."""
    steps = [key for key in rows[0] if key not in ("group", "paper")]
    left, gap = 3.4, 1.45  # data units: the names' column, the distance between steps
    width, y, group = left + gap * len(steps), 0.0, None
    places = []
    for row in rows:
        if row["group"] != group:
            group, y = row["group"], y - (GROUP_GAP if places else 0.0)
            places.append((y, None, group))
            y -= HEADING
        places.append((y, row, None))
        y -= ROW
    scale = 8.0 / width  # inches a data unit: the figure is 8 inches wide, so its text shows at its own size on an 800-pixel page
    title = textwrap.fill(title, TITLE_LETTERS)
    top = 1.35 + title.count("\n") * TITLE_LINE / scale
    letters = min(HEADER_LETTERS, int(gap * scale / HEADER_LETTER))  # many steps leave narrow columns: their names break earlier, so that two never touch
    fig, ax = plt.subplots(figsize=(8.0, (top - y + 0.75) * scale))
    ax.set(xlim=(0, width), ylim=(y - 0.35, top + 0.4), aspect="equal")
    ax.axis("off")
    fig.subplots_adjust(0.01, 0.01, 0.99, 0.99)
    ax.text(0, top + 0.3, title, fontsize=13, fontweight="bold", va="top")
    centres = [left + gap * (i + 0.5) for i in range(len(steps))]
    for x, step in zip(centres, steps, strict=True):
        ax.text(x, 0.3, textwrap.fill(step, letters), fontsize=10.5, ha="center", va="bottom")
    for at, row, name in places:
        if row is None:
            ax.text(0, at, name, fontsize=11, color="#555b62", va="center", style="italic")
            continue
        ours = row["paper"].startswith("*")
        colour = OURS if ours else COLOUR
        ax.text(0.12, at, row["paper"].lstrip("*"), fontsize=11, va="center", color=colour if ours else "black", fontweight="bold" if ours else "normal")
        for x, step in zip(centres, steps, strict=True):
            mark(ax, x, at, row[step], colour)
    x = 0.32
    for value, label in zip(MARKS, ("does it", "partly", "no"), strict=True):
        mark(ax, x, y - 0.05, value, COLOUR)
        ax.text(x + 0.25, y - 0.05, label, fontsize=10.5, va="center")
        x += 1.75
    fig.savefig(out, dpi=200)
    plt.close(fig)


def main() -> int:
    """Command line (module docstring)."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--title", required=True, help="the figure's one message")
    args = parser.parse_args()
    with args.csv.open(newline="") as file:
        rows = list(csv.DictReader(file))
    if not rows:
        raise SystemExit(f"{args.csv} has no row: write one row a paper.")
    draw(rows, args.title, args.out)
    print(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
