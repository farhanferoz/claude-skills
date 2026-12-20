"""Tests for explainer_fold: a page of several sections folds each one, and has no index above them.

Run: python3 -m pytest scripts/test_explainer_fold.py -q   (from the skill folder; under a second)
"""

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))
from explainer_fold import fold_problem, foldable  # noqa: E402

SECTIONS = {"one": '<h2 id="one">Why?</h2><p>text</p>', "two": '<h2 id="two">How?</h2><p>more</p>'}


def test_a_folded_section_keeps_its_heading_outside_and_no_section_is_left_out() -> None:
    body = foldable(SECTIONS, {"Part": ["one", "two"]})
    assert re.findall(r'<section class="fold"><h2 id="(\w+)">[^<]*</h2><div class="inside"><p>(\w+)</p></div></section>', body) == [("one", "text"), ("two", "more")]
    with pytest.raises(ValueError, match="every section belongs to one part"):
        foldable(SECTIONS, {"Part": ["one"]})


def test_only_a_page_whose_every_section_folds_with_no_index_above_passes() -> None:
    assert fold_problem(foldable(SECTIONS)) is None
    assert fold_problem(SECTIONS["one"]) is None  # one section: nothing to fold
    assert "1 of 3 sections do not fold" in (fold_problem(foldable(SECTIONS) + '<h2 id="three">Late</h2>') or "")
    assert "index" in (fold_problem('<table><tr><td><a href="#one">Why?</a></td></tr></table>' + foldable(SECTIONS)) or "")
