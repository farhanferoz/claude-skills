"""Tests for explainer_budget: each case is a failure seen on the covariance-forms explainer (Nov 2026).

Run: python3 -m pytest scripts/test_explainer_budget.py -q   (from the skill folder; seconds; needs pandoc)
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))
from explainer_budget import (  # noqa: E402
    BANNER_ID, Budget, BudgetError, Section, Standard, check_page, check_written, measure_page, prose_words, word_table, written_table,
)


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


# The written page: the rendered HTML, held to a standard page's own longest block, cell and run (10 Dec 2026).


def slotted(slot: str, n: int) -> str:
    return f'<p data-slot="{slot}">{words(n)}</p>'


FIGURE = "<svg><path d='M0 0'/></svg>"
TABLE = "<table>" + "".join(f"<tr><td>{words(8)}</td></tr>" for _ in range(30)) + "</table>"


def html_page(*sections: str) -> str:
    return "<html><body><h1>Title</h1>" + "".join(f"<h2>{k}. Section</h2>{body}" for k, body in enumerate(sections)) + "</body></html>"


def fold(*entries: str) -> str:
    """A fold whose entries are the given HTML."""
    return "<details><summary>Symbols</summary>" + "".join(entries) + "</details>"


STANDARD_HTML = html_page(slotted("lead", 40) + FIGURE + slotted("caption", 30) + f"<table><tr><td>{words(10)}</td></tr></table>" + fold(f"<ul><li>{words(25)}</li><li>{words(3)}</li></ul>"))


@pytest.fixture
def standard(tmp_path: Path) -> Standard:
    """A standard page whose longest block, cell, run and fold entry are known: 40, 10, 40 and 25 words."""
    page = tmp_path / "standard.html"
    page.write_text(STANDARD_HTML)
    return Standard.from_page(page)


def test_the_standard_is_measured_from_the_page_not_typed_and_passes_its_own_check(standard: Standard) -> None:
    longest_block, longest_cell, longest_run, longest_fold = 40, 10, 40, 25  # what the fixture's page holds
    assert (standard.paragraph, standard.cell, standard.run, standard.fold) == (longest_block, longest_cell, longest_run, longest_fold)
    check_written(STANDARD_HTML, standard)


def test_a_paragraph_denser_than_the_standard_is_refused_in_a_one_figure_section(standard: Standard) -> None:
    with pytest.raises(BudgetError, match=r"0\. Section: lead block of 150 words, the standard's longest paragraph is 40"):
        check_written(html_page(slotted("lead", 150) + FIGURE), standard)


def test_a_section_with_many_figures_captions_and_table_rows_passes_however_large_its_total(standard: Standard) -> None:
    body = slotted("lead", 30) + "".join(FIGURE + slotted("caption", 40) for _ in range(3)) + TABLE
    [section] = check_written(html_page(body), standard)
    assert sum(b.words for b in section.blocks) + sum(section.cells) > 3 * standard.paragraph  # a section-total bar would have refused this


def test_prose_with_no_slot_is_refused_and_named(standard: Standard) -> None:
    with pytest.raises(BudgetError, match="prose with no slot .*'word word"):
        check_written(html_page(slotted("lead", 5) + FIGURE + f"<p>{words(5)}</p>"), standard)
    controls = '<label for="s">step 3 of 9</label><input type="range" id="s"><button>play</button>'
    check_written("<html><head><title>" + words(13) + "</title></head>" + html_page(slotted("lead", 5) + FIGURE + controls)[6:], standard)  # tab title and control text are not prose


def test_an_empty_svg_between_two_paragraphs_does_not_split_the_run_but_a_drawn_one_does(standard: Standard) -> None:
    halves = slotted("step", 25), slotted("step", 25)
    with pytest.raises(BudgetError, match="unbroken run of 50 words, the standard's longest run is 40"):
        check_written(html_page(halves[0] + "<svg></svg>" + halves[1]), standard)  # the decoy
    check_written(html_page(halves[0] + FIGURE + halves[1]), standard)  # a shown figure ends the run


def test_a_semicolon_in_a_caption_is_refused_but_not_in_maths(standard: Standard) -> None:
    check_written(html_page(slotted("lead", 5) + FIGURE + '<p data-slot="caption">a map <math><mi>x;y</mi></math> shown.</p>'), standard)
    with pytest.raises(BudgetError, match="semicolon in prose block 'the curve rises; the other falls.'"):
        check_written(html_page(FIGURE + '<p data-slot="caption">the curve rises; the other falls.</p>'), standard)


def test_slots_are_counted_per_section(standard: Standard) -> None:
    two_leads = slotted("lead", 5) + slotted("lead", 5) + FIGURE + FIGURE + slotted("caption", 5) + slotted("caption", 5) + slotted("caption", 5)
    with pytest.raises(BudgetError) as err:
        check_written(html_page(two_leads, slotted("lead", 5) + '<p data-slot="aside">x y</p>'), standard)
    assert "2 lead blocks" in str(err.value) and "3 captions for 2 figures" in str(err.value) and "unknown slot 'aside'" in str(err.value)


def test_folds_hidden_text_and_inline_maths_are_not_prose_and_only_shown_things_break_a_run() -> None:
    body = (f'<p data-slot="lead">{words(3)} <math><mi>x</mi></math> {words(3)}</p><details><summary>Words</summary><p>{words(7)}</p></details>'
            f'<p hidden>{words(9)}</p><div style="display: none">{words(9)}</div><input type="range">{slotted("step", 4)}'
            f'<math display="block"><mi>y</mi></math>{slotted("step", 2)}<math display="block"></math>{slotted("step", 1)}')
    [section] = measure_page(html_page(body))
    assert (section.runs, section.folded, section.equations) == ([6, 4, 3], 8, 1)  # the empty display maths does not break; the fold is counted apart


def test_plot_text_is_read_from_the_figure_json_and_hover_text_is_not(standard: Standard) -> None:
    layout = {"title": {"text": words(41)}, "annotations": [{"text": "short", "hovertext": words(90)}]}
    call = f'<div id="f1" class="plotly-graph-div"></div><script>Plotly.newPlot("f1", [{{"name": "a", "hovertext": "{words(90)}"}}], {json.dumps(layout)}, {{}})</script>'
    [section] = measure_page(html_page(call))
    assert (section.figures, sorted(section.figure_text)) == (1, [1, 1, 41])
    with pytest.raises(BudgetError, match="figure text of 41 words"):
        check_written(html_page(call), standard)
    assert "fig text" in written_table([section], standard)


def test_katex_glyph_text_and_aria_hidden_text_are_maths_and_a_katex_display_is_display_maths() -> None:
    glyphs = f'<span class="katex-html">{words(30)}<svg><path d="M0 0"/></svg></span>'
    inline = f'<span class="katex"><span class="katex-mathml"><math><mi>x</mi></math></span>{glyphs}</span>'
    display = f'<span class="katex-display"><span class="katex"><span class="katex-mathml"><math display="block"><mi>y</mi></math></span>{glyphs}</span></span>'
    body = f'<p data-slot="step">{words(4)} {inline} {words(4)}</p>{display}<p data-slot="step">{words(2)}</p><p aria-hidden="true">{words(9)}</p>'
    [section] = measure_page(html_page(body))
    assert (section.runs, section.equations, section.figures) == ([8, 2], 1, 0)  # the glyphs are no words and no drawing; inline maths does not break


def test_a_fold_entry_longer_than_the_standards_is_refused_whatever_its_tag_and_maths_is_not_counted(standard: Standard) -> None:
    check_written(html_page(fold(f"<p>{words(25)} \\(a_k + b_k\\)</p>", f"<div>{words(25)}</div>")), standard)  # at the bar, maths excluded: passes
    check_written(html_page(fold(f"{words(13)}<div>{words(13)}</div>")), standard)  # text before a block is a block of its own, not joined to it
    for entry in (f"<p>{words(26)}</p>", f"<div>{words(26)}</div>", f"<table><tr><td>{words(26)}</td></tr></table>", f"{words(26)}"):
        with pytest.raises(BudgetError, match="folded block of 26 words, the standard's longest fold entry is 25: 'word word"):
            check_written(html_page(fold(entry)), standard)
    with pytest.raises(BudgetError, match="folded block of 31 words"):  # the summary is the first block: a long one is a block too
        check_written(html_page(f"<details><summary>{words(31)}</summary><p>{words(2)}</p></details>"), standard)
    [section] = measure_page(html_page(fold(f"<p>{words(20)}</p><p>{words(20)}</p>")))
    assert (section.folded, section.fold_blocks) == (41, [1, 20, 20])  # the section's folded total is the sum of its blocks, never a bar
    [long_entry] = measure_page(html_page(fold(f"<p>{words(26)}</p>")))
    assert written_table([long_entry], standard).splitlines()[-1].split()[-1] == "1"  # the printed table counts what the check refuses, not only long paragraphs


def test_a_standard_with_no_fold_holds_folds_to_its_longest_paragraph(tmp_path: Path) -> None:
    page = tmp_path / "plain.html"
    page.write_text(html_page(slotted("lead", 12) + FIGURE))
    plain = Standard.from_page(page)
    check_written(html_page(fold(f"<p>{words(12)}</p>")), plain)
    with pytest.raises(BudgetError, match="the standard's longest fold entry is 12"):
        check_written(html_page(fold(f"<p>{words(13)}</p>")), plain)


@pytest.mark.parametrize(
    ("block", "refused"),
    [
        ('<p data-slot="caption">Because the curve rises, the other falls.</p>', True),
        ('<p data-slot="caption">The curve rises. Because the other falls, it ends.</p>', True),
        ('<table><tr><td>Because it rises</td></tr></table>', True),
        ('<p data-slot="caption">The curve rises because the other falls. The Because of it is a name.</p>', False),
    ],
)
def test_a_sentence_opening_with_because_is_refused_in_prose_and_table_cells(standard: Standard, block: str, refused: bool) -> None:
    page = html_page(FIGURE + block)
    if refused:
        with pytest.raises(BudgetError, match='sentence opens with "Because" in (prose block|table cell)'):
            check_written(page, standard)
    else:
        check_written(page, standard)


def test_the_draft_banner_is_no_prose_so_a_page_whose_only_unslotted_text_is_the_banner_passes(standard: Standard) -> None:
    banner = f'<p id="{BANNER_ID}">Draft, not cleared by a reader<br>objectives 15-23: NOT ACCEPTED by the owner</p>'
    lead = 5  # words of the section's one block
    page = html_page(slotted("lead", lead) + FIGURE).replace("<h1>", banner + "<h1>")
    [section] = check_written(page, standard)
    assert [b.words for b in section.blocks] == [lead]
    with pytest.raises(BudgetError, match="prose with no slot"):
        check_written(page.replace(f'id="{BANNER_ID}"', 'id="other"'), standard)
