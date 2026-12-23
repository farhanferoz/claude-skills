"""Tests for explainer_defined: the refused equations are the two-stage page's own versions of 2 Dec 2026.

Run: python3 -m pytest scripts/test_explainer_defined.py -q   (from the skill folder; under a second)
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))
from explainer_defined import DefinedError, check_defined, check_page, symbol_problems  # noqa: E402

WORDS = ["f(x)", "N, U, t₃", "s, σ"]
A_11_48 = [
    r"y &= f(x) + ε",
    r"f(x) &= \frac{x_1 + x_2 + x_3 + x_4 + x_5}{5 + 4 s^2}",
    r"ε &\sim N(0,\, σ^2), \quad σ^2 = \frac{s^2}{5 + 4 s^2}",
    r"x_j &= y + e_j, \quad e_j \sim N(0,\, s^2) \quad (j = 1, \dots, 5)",
    r"p &= \frac{5}{5 + 4 s^2}",
]
B_11_48 = [r"y &= f(x) + ε", r"f(x) &= 10\,\sin(\pi x_1 x_2)", r"ε &\sim N(0,\, σ^2)", r"σ^2 &= \mathrm{Var}(f(x))\,\frac{1 - p}{p}", r"x_j &\sim U(0,\, 1) \quad (j = 1, \dots, 10)"]
A_NOW = [
    r"y &\;=\; f(x) + ε",
    r"f(x) &\;=\; p\,\bar{x}, \quad \bar{x} = \dfrac{x_1 + x_2 + x_3 + x_4 + x_5}{5}",
    r"ε &\;\sim\; N(0,\, σ^2), \quad σ^2 = 0.5^2\,(1 - p)",
    r"x_j &\;=\; y + e_j, \quad e_j \sim N(0,\, s^2) \quad (j = 1, \dots, 5)",
    r"s^2 &\;=\; \dfrac{5\,(1 - p)}{4\,p}",
    r"y &\;\sim\; N(0,\, 0.5^2)",
    r"p &\;=\; \text{share of } y \text{ that can be predicted (slider)}",
]
MARKS = {"rows": "500 rows", "f(x)": "the best possible prediction"}


def test_the_versions_the_owner_found_wrong_are_refused_and_the_last_is_not() -> None:
    assert set(symbol_problems(A_11_48, WORDS)) == {"symbol s is used but not defined in its equations", "symbol p is defined but never used"}
    assert symbol_problems(B_11_48, WORDS) == ["symbol p is used but not defined in its equations"]
    assert symbol_problems(A_NOW, WORDS) == []
    assert symbol_problems([r"\hat{y}(x) &= \sum_{c=1}^{k} p_c(x)\, v_c"], WORDS)[0] == "symbol x is used but not defined in its equations"
    assert "symbol N is used but not defined in its equations" in symbol_problems(A_NOW, ["the Normal law"])
    assert symbol_problems(A_NOW, []) == ["symbol N is used but not defined in its equations"]


def fig(names: list[str | None], axes: list[str], shapes: list[str | None] = ()) -> dict:
    """A Plotly figure as its JSON: traces with the given names, an axis titled by each of `axes` (title as a string or {"text"}), a shape named by each of `shapes`."""
    layout = {f"{'xy'[k % 2]}axis{k // 2 or ''}": {"title": a if k % 2 else {"text": a}} for k, a in enumerate(axes)}
    return {"data": [{"name": n} for n in names], "layout": {**layout, "shapes": [{"type": "rect", "name": n} for n in shapes]}}


class Figure:
    """What a Plotly Figure offers the check: its JSON."""

    def __init__(self, spec: dict) -> None:
        self.spec = spec

    def to_plotly_json(self) -> dict:
        return self.spec


@pytest.mark.parametrize(
    ("figures", "marks", "says"),
    [
        ([fig(["rows", "f(x)", "row beyond 3 SD"], [])], MARKS, "'row beyond 3 SD' is drawn"),
        ([fig(["rows", "f(x)", None], [])], MARKS, "no name"),
        ([fig(["rows"], [])], MARKS, "'f\\(x\\)' is in the section's marks but not drawn"),
        ([fig(["rows", "f(x)"], ["z₁ (others fixed)"])], MARKS, "z is not defined"),
        ([fig(["rows", "f(x)"], ["x̄ = (x₁ + x₂) / 5"]), fig([], ["rows (log scale)", "z₂"])], MARKS, "z is not defined"),  # a second figure's axis is read too
        ([fig(["rows", "f(x)"], [], ["the 3 SD band", None])], {**MARKS, "the 3 SD band": "rows beyond"}, "a layout shape has no name"),
        ([fig(["rows", "f(x)"], [], ["the 3 SD band"])], MARKS, "'the 3 SD band' is drawn but not in the section's marks"),
        ([fig(["rows", "f(x)"], [])], {**MARKS, "the 3 SD band": "rows beyond"}, "'the 3 SD band' is in the section's marks but not drawn"),
    ],
)
def test_an_unexplained_drawing_is_refused_whether_a_trace_a_shape_or_an_axis_title(figures: list[dict], marks: dict[str, str], says: str) -> None:
    ok = [fig(["rows", "f(x)"], ["x̄ = (x₁ + x₂) / 5", "rows (log scale)"], ["the 3 SD band"])]
    check_defined("toys", [A_NOW], WORDS, ok, {**MARKS, "the 3 SD band": "rows beyond"})
    check_defined("toys", [A_NOW], WORDS, [Figure(ok[0])], {**MARKS, "the 3 SD band": "rows beyond"})  # a Plotly Figure is read through its JSON
    with pytest.raises(DefinedError, match=says):
        check_defined("toys", [A_NOW], WORDS, figures, marks)


EQUATION = '<math display="block"><mi>g</mi></math>'
FIGURE = '<svg><rect width="9" height="9"/><text>{}</text></svg>'
QUANTITIES = "## Quantities\n\n| Quantity | Symbol | How it is computed | Never called |\n|---|---|---|---|\n| hedge ratio | h | least squares of Y on X | amount, ratio, quantity, trader's share, plan, box |\n| spread | g | Y - hX | |\n"


@pytest.mark.parametrize(
    ("body", "says"),
    [
        (EQUATION + FIGURE.format("the hedge ratios"), None),  # the proper name holds a ruled-out word
        ("<p>No figure, nothing to show.</p>", None),
        (EQUATION + FIGURE.format("") + "<details><p>the amount</p></details>", None),  # what is folded is not met
        (FIGURE.format("") + EQUATION, "s: its first figure stands above its first equation"),
        (FIGURE.format("") + f"<details>{EQUATION}</details>", "s: it draws a figure and shows no equation"),
        (EQUATION + FIGURE.format("Amounts held"), "s: it says 'amount' for the hedge ratio"),
        (EQUATION + "<p>Two quantities</p>", "s: it says 'quantity' for the hedge ratio"),
        (EQUATION + "<p>The trader’s share</p>", "s: it says 'trader's share' for the hedge ratio"),
        (EQUATION + "<label>The amount held</label>", "s: it says 'amount' for the hedge ratio"),
        (f"<p>An icon {FIGURE.format('')} in a line</p>{EQUATION}", None),
        (f"<ul><li>{FIGURE.format('')} an icon in a list</li></ul>{EQUATION}", None),
        (f"<p>{FIGURE.format('an axis')}</p>{EQUATION}", "s: its first figure stands above its first equation"),  # a chart, whatever it is wrapped in
        (f"<table><tr><td><img src='a.png'></td></tr></table>{EQUATION}", "s: its first figure stands above its first equation"),
        (f"<table><tr><td><div id='g'></div></td></tr></table>{EQUATION}<script>Plotly.newPlot('g', [], {{}})</script>", "s: its first figure stands above its first equation"),
        (f"<div><p>Lead<div>{FIGURE.format('')}</div></div>{EQUATION}", "s: its first figure stands above its first equation"),  # a <p> nobody closed
        (f"<table><tr><td><svg hidden><rect/></svg><img hidden src='a.png'>yes</td></tr></table>{EQUATION}", None),
        (EQUATION + "<p>Three planes on the hedge-ratio path</p>", None),  # "planes" is no plural of "plan", and a hyphen makes no other name
        (EQUATION + "<p>Two boxes</p>", "s: it says 'box' for the hedge ratio"),
        (EQUATION + "<p>Sold by the trader's</p><p>Share prices</p>", None),  # no phrase runs from one block into the next
        (f"<table><tr><td>{FIGURE.format('')}</td></tr></table>{EQUATION}", "s: its first figure stands above its first equation"),
        (EQUATION + "<p>The ratio of Y to X</p>", "s: it says 'ratio' for the hedge ratio"),
        ('<math display="block"><mi>h</mi><mtext>the amount of X</mtext></math>', "s: it says 'amount' for the hedge ratio"),
        ("<h3>Which\n amount?</h3>", "s: it says 'amount' for the hedge ratio"),
        (EQUATION + "<p>the hedge\n  ratio</p>", None),  # a line break of the source is a space on the page
        (f"<table><tr><td>{EQUATION}</td><td>its meaning</td></tr></table>" + FIGURE.format(""), None),
        (f"<h2 id='s'>Which <b>amount</b>?</h2>{EQUATION}", "s: it says 'amount' for the hedge ratio"),
        ("<h2 id='t'>Which amount?</h2>", None),  # section t is not one to check
    ],
)
def test_a_reader_meets_the_equation_first_and_each_quantity_by_its_one_name(tmp_path: Path, body: str, says: str | None) -> None:
    """The page of 23 Dec 2026 its owner could not follow: equations below the figures, "amounts" for its hedge ratios."""
    agreement = tmp_path / "agreement.md"
    agreement.write_text(QUANTITIES)
    page = body if body.startswith("<h2") else f"<h2 id='s'>How?</h2>{body}"
    if says is None:
        check_page(page, {"s"}, agreement)
    else:
        with pytest.raises(DefinedError, match=says):
            check_page(page, {"s"}, agreement)
