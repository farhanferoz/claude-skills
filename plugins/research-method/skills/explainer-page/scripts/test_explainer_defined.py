"""Tests for explainer_defined: the refused equations are the two-stage page's own versions of 2 Dec 2026.

Run: python3 -m pytest scripts/test_explainer_defined.py -q   (from the skill folder; under a second)
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))
from explainer_defined import DefinedError, check_defined, symbol_problems  # noqa: E402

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


@pytest.mark.parametrize(
    ("names", "axes", "marks", "says"),
    [
        (["rows", "f(x)", "row beyond 3 SD"], [], MARKS, "'row beyond 3 SD' is drawn"),
        (["rows", "f(x)", None], [], MARKS, "no name"),
        (["rows"], [], MARKS, "'f\\(x\\)' is in the section's marks but not drawn"),
        (["rows", "f(x)"], ["z₁ (others fixed)"], MARKS, "z is not defined"),
    ],
)
def test_an_unexplained_drawing_is_refused(names: list[str | None], axes: list[str], marks: dict[str, str], says: str) -> None:
    check_defined("toys", [A_NOW], WORDS, ["rows", "f(x)"], ["x̄ = (x₁ + x₂) / 5", "rows (log scale)"], MARKS)
    with pytest.raises(DefinedError, match=says):
        check_defined("toys", [A_NOW], WORDS, names, axes, marks)
