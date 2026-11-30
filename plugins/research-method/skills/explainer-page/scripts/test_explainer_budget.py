"""Tests for explainer_budget: each case is a failure seen on the covariance-forms explainer (Nov 2026).

Run: python3 -m pytest scripts/test_explainer_budget.py -q   (from the skill folder; seconds)
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))
from explainer_budget import Budget, BudgetError, Section, check_page, prose_words, word_table  # noqa: E402

WORDS = " ".join(["word"] * 10)


def section(**kw: object) -> Section:
    base = {"title": "3. The patterns", "lead": "Two whole-field shapes that move together.",
            "symbols": [("M", "the patterns, one column each")], "captions": ["Left: the two patterns."],
            "takeaway": "Points move together where both patterns are large."}
    return Section(**{**base, **kw})


def test_a_short_section_passes_and_maths_is_not_prose() -> None:
    check_page([section(lead=r"The covariance \(\Sigma = M M^\top + D\) of the next step, shown as a map.")])
    prose_left = 3  # "and", "bold", "done": maths, tags and the entity are not words
    assert prose_words(r"\(\Sigma = M M^\top\) and $a_k$ <b>bold</b> &amp; done") == prose_left


def test_an_over_long_lead_is_refused_and_named() -> None:
    with pytest.raises(BudgetError, match=r"7\. The dial: lead has 60 words, cap 45"):
        check_page([section(title="7. The dial", lead=" ".join([WORDS] * 6))])


def test_text_moved_from_the_lead_into_the_symbols_is_still_refused() -> None:
    # 27-30 Nov, row 7: a 60-word cap on its lead moved the text into a 171-word symbol list (12 entries of about 14
    # words) and two captions of 58 and 76 words; every symbol entry stayed under its own cap.
    entry = " ".join(["word"] * 13)
    moved = section(lead=" ".join(["word"] * 40), symbols=[(f"s{i}", entry) for i in range(12)],
                    captions=[" ".join(["word"] * 58), " ".join(["word"] * 76)])
    with pytest.raises(BudgetError) as err:
        check_page([moved])
    assert "symbols has" in str(err.value) and "total has" in str(err.value)
    assert "longest caption" in str(err.value)


def test_the_budget_is_per_page_configurable() -> None:
    long_lead = section(lead=" ".join([WORDS] * 6))
    check_page([Section(**{**long_lead.__dict__, "budget": Budget(lead=80, section_total=400)})])


def test_the_word_table_lists_every_section() -> None:
    table = word_table([section(), section(title="10. Why the fit and the scores disagree")])
    assert "3. The patterns" in table and "10. Why the fit" in table and "total" in table.splitlines()[0]
