"""Tests for explainer_budget: each case is a failure seen on the covariance-forms explainer (Nov 2026).

Run: python3 -m pytest scripts/test_explainer_budget.py -q   (from the skill folder; seconds; needs pandoc)
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))
from explainer_budget import Budget, BudgetError, Section, check_page, prose_words, word_table  # noqa: E402


def words(n: int) -> str:
    return " ".join(["word"] * n)


@pytest.fixture
def budget(tmp_path: Path) -> Budget:
    """A reference whose longest paragraph and cell are known: 30 and 8 words (plus its row label)."""
    ref = tmp_path / "approved.md"
    ref.write_text(f"# Approved\n\n{words(30)}\n\n| Term | Meaning |\n|---|---|\n| T | {words(8)} |\n")
    return Budget.from_reference(ref)


def section(**kw: object) -> Section:
    base = {"title": "3. The patterns", "lead": "Two whole-field shapes that move together.",
            "symbols": [("M", "the patterns, one column each")], "captions": ["Left: the two patterns."],
            "takeaway": "Points move together where both patterns are large."}
    return Section(**{**base, **kw})


def test_the_reference_is_measured_by_the_shared_density_module(budget: Budget) -> None:
    longest_paragraph, longest_cell = 30, 8  # what the fixture's reference holds
    assert (budget.paragraph, budget.cell) == (longest_paragraph, longest_cell)


def test_a_crisp_page_passes_however_many_sections_and_maths_is_not_prose(budget: Budget) -> None:
    check_page([section(title=f"{k}. A section") for k in range(40)], budget)  # length is not a fault
    prose_left = 3  # "and", "bold", "done": maths, tags and the entity are not words
    assert prose_words(r"\(\Sigma = M M^\top\) and $a_k$ <b>bold</b> &amp; done") == prose_left


def test_a_lead_denser_than_the_reference_is_refused_and_named(budget: Budget) -> None:
    with pytest.raises(BudgetError, match=r"7\. The dial: lead has 31 words; the reference's longest paragraph is 30"):
        check_page([section(title="7. The dial", lead=words(31))], budget)


def test_text_moved_into_a_symbol_or_caption_is_still_refused(budget: Budget) -> None:
    # 27-30 Nov, row 7: a cap on its lead moved the text into long symbol entries and captions of 58 and 76 words.
    moved = section(lead="Short lead.", symbols=[("c", words(14))], captions=[words(58), words(76)])
    with pytest.raises(BudgetError) as err:
        check_page([moved], budget)
    assert "symbol c has 15 words" in str(err.value) and "caption 2 has 76 words" in str(err.value)


def test_without_a_reference_nothing_is_refused_and_the_table_says_so() -> None:
    check_page([section(lead=words(500))], None)
    table = word_table([section(), section(title="10. Why the fit and the scores disagree")], None)
    assert table.startswith("NO REFERENCE") and "10. Why the fit" in table
