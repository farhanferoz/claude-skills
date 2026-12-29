"""Tests for publish_issue: what stops a note before it reaches an issue. No network.

Run: python3 -m pytest plugins/research-report/skills/results-note -q   (under a second)
"""

import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import github_page
import publish_issue as pi

INLINE = '<math-renderer class="js-inline-math" style="display: inline-block">$x$</math-renderer>'
DISPLAY = '<math-renderer class="js-display-math" style="display: block">$$\na\n$$</math-renderer>'


def _no_upload(path: Path) -> str:
    raise AssertionError(f"unexpected upload of {path}")


def test_internal_sources_dropped_and_code_above_refused() -> None:
    note = "# T\n\nBody line.\n\n## Internal sources\n\n- job 1234567 in /home/me/run\n"
    body = pi.build_body(note, Path("."), pi.INTERNAL_CODE_RES, _no_upload)
    assert "1234567" not in body
    assert "/home/me" not in body
    with pytest.raises(pi.NoteRefusedError, match="job number"):
        pi.build_body("# T\n\nRan as job 1234567.\n\n## Internal sources\n", Path("."), pi.INTERNAL_CODE_RES, _no_upload)
    identifiers = "arXiv:physics/0605197, doi:10.1080/0015198X.2026.1, papers.cfm?abstract_id=6615698.\n"
    assert "0605197" in pi.build_body(identifiers, Path("."), pi.INTERNAL_CODE_RES, _no_upload)  # published identifiers are not job numbers


def test_project_pattern_adds_to_the_shared_list() -> None:
    patterns = pi.internal_patterns([r"\bTKT-\d+\b"])
    with pytest.raises(pi.NoteRefusedError, match="TKT-12"):
        pi.build_body("See TKT-12.\n", Path("."), patterns, _no_upload)
    with pytest.raises(pi.NoteRefusedError, match="job number"):
        pi.build_body("Job 1234567.\n", Path("."), patterns, _no_upload)


def test_local_images_rewritten_through_uploader(tmp_path: Path) -> None:
    (tmp_path / "figures").mkdir()
    (tmp_path / "figures" / "a.png").write_bytes(b"png")
    text = "![A](figures/a.png) and ![web](https://example.org/w.png) and `![code](figures/a.png)`\n"
    out = pi.rewrite_images(text, tmp_path, lambda p: f"https://up/{p.name}")
    assert out == "![A](https://up/a.png) and ![web](https://example.org/w.png) and `![code](figures/a.png)`\n"


@pytest.mark.parametrize(
    ("text", "fragment"),
    [("[the data](data.csv)\n", "not an image"), ("![gone](figures/missing.png)\n", "not found"), ("![v](figures/a.svg)\n", "convert it to PNG")],
)
def test_other_local_links_refused(tmp_path: Path, text: str, fragment: str) -> None:
    with pytest.raises(pi.NoteRefusedError, match=fragment):
        pi.rewrite_images(text, tmp_path, _no_upload)


@pytest.mark.parametrize(
    ("html", "fragment"),
    [
        ("<pre><code>x = 1</code></pre>", "code block"),
        (f'<p>{INLINE}</p><math-renderer class="js-inline-math">$a<em>b</em>c$</math-renderer>', "italics inside maths"),
        ('<p dir="auto">text<br>\n$$<br>\nx<br>\n$$</p>', "literal"),
    ],
)
def test_render_check_refuses(html: str, fragment: str) -> None:
    with pytest.raises(pi.NoteRefusedError, match=fragment):
        pi.check_render(html)


def test_render_check_counts_formulas_and_allows_em_and_code_outside_maths() -> None:
    html = f"<p><em>word</em> {INLINE} {INLINE} <code>$$</code></p><p>{DISPLAY}</p>"
    assert pi.check_render(html) == pi.RenderCounts(inline=2, display=1)


def test_dry_run_uploads_nothing_and_writes_body(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "a.png").write_bytes(b"png")
    note = tmp_path / "note.md"
    note.write_text("No results yet. Wrapped\nline.\n\n![A](a.png)\n\n## Internal sources\n\n/home/x\n")
    monkeypatch.setattr(pi, "render_markdown", lambda body, repo: f"<p>{INLINE}</p>")
    monkeypatch.setattr(pi, "upload", lambda *a, **k: _no_upload(Path("x")))
    monkeypatch.setattr(pi, "_gh", lambda *args: "")

    def draw(rendered: str, title: str, pictures: dict[str, Path], out: Path, browser: str | None) -> tuple[Path, Path]:
        (out / "page.pdf").write_bytes(note.read_bytes())  # a page file that differs when the note does
        return out / "page.html", out / "page.pdf"

    monkeypatch.setattr(github_page, "draw", draw)
    out = tmp_path / "out"
    monkeypatch.chdir(tmp_path)  # a relative folder must reach the browser and the reader's brief as a full path
    code = pi.main([str(note), "--repo", "o/r", "--issue", "1", "--out", "out", "--upload-cache", str(tmp_path / "c.json")])
    body = (out / "body.md").read_text()
    assert code == 0
    assert "Wrapped line." in body
    assert "https://example.invalid/uploaded/a.png" in body
    assert "/home/x" not in body
    brief = (out / "reader_brief.md").read_text()
    assert str(out / "page.pdf") in brief
    assert not re.search("<[A-Z]+>", brief)  # every place in it is filled
    assert pi.main([str(note), "--repo", "o/r", "--issue", "1", "--out", str(out), "--upload-cache", str(tmp_path / "c.json"), "--publish"]) == 1
    note.write_text(note.read_text().replace("Wrapped\nline.", "It beats today's method."))
    capsys.readouterr()
    assert pi.main([str(note), "--repo", "o/r", "--issue", "1", "--out", str(out), "--upload-cache", str(tmp_path / "c.json")]) == 1
    assert "false once the method changes" in "".join(capsys.readouterr())


def test_the_reader_of_a_small_change_gets_the_change_alone(tmp_path: Path) -> None:
    posted = "# Title\n\nAn old paragraph.\n\n![A](https://h.org/old.png)\n\n## Kept\n\nAs it was.\n"
    body = posted.replace("old.png", "new.png").replace("## Kept", "A new\nparagraph with $x$.\n\n$$\nx = 1\n$$\n\n## Kept") + "\n## New\n\nAll of it new.\n"
    pi.write_brief(tmp_path, tmp_path / "page.pdf", pi.unread(body, posted, ""), body, posted)
    brief = (tmp_path / "reader_brief.md").read_text()
    assert "  - A new paragraph with $x$.\n  - $$ x = 1 $$\n" in brief
    assert "An old paragraph" not in brief
    assert "![A]" not in brief  # the same picture at another address
    assert "Kept" not in brief
    assert re.search(r"^- [0-9a-f]{12} New$", brief, re.MULTILINE)  # a new section is read whole


def test_banned_terms_refused_in_prose_with_their_replacement(tmp_path: Path) -> None:
    terms_file = tmp_path / "terms.txt"
    terms_file.write_text("# project names\ntwo[- ]stage => regression by classification (RBC)\nplain network => feed-forward network (FFN)\n")
    terms = pi.load_banned_terms(terms_file)
    with pytest.raises(pi.NoteRefusedError, match=r"line 3: 'Two-stage' -> write 'regression by classification \(RBC\)'"):
        pi.refuse_banned_terms("# T\n\nTwo-stage beats the plain network.\n", terms)
    pi.refuse_banned_terms("Config `two_stage_base.yaml`, link [x](https://h.org/two-stage) and $a_{two stage}$.\n", terms)
    (tmp_path / "bad.txt").write_text("two-stage\n")
    with pytest.raises(ValueError, match="REGEX => replacement"):
        pi.load_banned_terms(tmp_path / "bad.txt")


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        ("## References\n\n- Gu S, Kelly B, Xiu D (2020). Empirical asset pricing via machine learning.\n", "line 3: a reference with no link"),
        ("**References.**\n- Cont R (2001). Empirical properties of asset returns.\n", "line 2: a reference with no link"),
        ("Data on [the site](https://www.nber.org/).\n", "front page"),
        ("See [his page](https://dachxiu.chicagobooth.edu/people/dacheng-xiu) for data.\n", "person's page"),
        ("| Gu, Kelly and Xiu | Dacheng Xiu's homepage |\n", "'homepage'"),
    ],
)
def test_references_must_reach_the_source(text: str, fragment: str) -> None:
    with pytest.raises(pi.NoteRefusedError, match=fragment):
        pi.refuse_indirect_references(text)


def test_direct_references_allowed() -> None:
    pi.refuse_indirect_references(
        "## References\n\n- Gu S et al. (2020). [Empirical asset pricing](https://doi.org/10.1093/rfs/hhaa009).\n"
        "- [Paper PDF](https://www.math.nyu.edu/~avellane/AvellanedaLeeStatArb20090616.pdf)\n\n## Next\n\n- an item with no link\n"
    )


NOTE = "# T\n\nOne line.\n\n## Notation\n\n| Symbol | Meaning |\n|---|---|\n| $x$ | an input |\n\n## Result\n\nHere $x$ is large.\n"


def test_maths_of_the_shared_checker_stops_a_note_and_an_overview_defines_for_its_set() -> None:
    with pytest.raises(pi.NoteRefusedError, match="undefined-symbol"):
        pi.build_body("# T\n\nIt holds:\n\n$$\nx = 1\n$$\n", Path("."), pi.INTERNAL_CODE_RES, _no_upload)
    assert pi.build_body("# T\n\nHere $x$ is large.\n", Path("."), pi.INTERNAL_CODE_RES, _no_upload, notation=NOTE)
    with pytest.raises(pi.NoteRefusedError, match="refuses .*operatorname"):
        pi.build_body(NOTE + "\n$\\operatorname{Var}(x)$\n", Path("."), pi.INTERNAL_CODE_RES, _no_upload)


def test_only_a_report_on_these_words_lets_a_section_through() -> None:
    marks = list(pi.sections(NOTE))
    assert list(pi.sections(NOTE).values()) == ["T", "Notation", "Result"]
    report = "".join(f"read {m} s: says it\n" for m in marks)
    with pytest.raises(pi.NoteRefusedError, match="not read: .*'Result'"):
        pi.refuse_unread(NOTE, "", "")
    pi.refuse_unread(NOTE, "", report + "no points\n")
    with pytest.raises(pi.NoteRefusedError, match="open: the sign is wrong"):
        pi.refuse_unread(NOTE, "", report + "- [open] the sign is wrong\n")
    changed = NOTE.replace("large", "small")
    assert list(pi.unread(changed, NOTE, "").values()) == ["Result"]  # what is posted word for word needs no reader
    with pytest.raises(pi.NoteRefusedError, match="'Result'"):
        pi.refuse_unread(changed, "", report + "no points\n")
    new = next(iter(pi.unread(changed, NOTE, "")))
    pi.refuse_unread(changed, "", report + f"- [small] a word => changed it\nfixed as {new}\n")
    can_go = report + '- [cut] Notation: "One ... line.", 2 words => side detail\n'
    with pytest.raises(pi.NoteRefusedError, match="can go and is still there"):
        pi.refuse_unread(NOTE, "", can_go)
    pi.refuse_unread(NOTE, "", can_go.replace("[cut]", "[kept]"))
    with pytest.raises(pi.NoteRefusedError, match="a figure's words"):
        pi.refuse_unread(NOTE, "", report + '- [cut] Result: "Drawn in the picture", 4 words => said twice\n', NOTE)
    gone = NOTE.replace("One line.", "One more.")  # its first word stands, the passage does not
    pi.refuse_unread(gone, "", can_go + f"fixed as {next(iter(pi.unread(gone, NOTE, '')))}\n")


def test_the_growth_of_a_note_names_the_section_that_grew() -> None:
    longer = NOTE.replace("is large", "is large and grows on")
    assert pi.growth(pi.section_lengths(NOTE), pi.section_lengths(longer)).endswith("now: 'Result' +3")


def test_a_figure_address_is_not_a_change() -> None:
    assert pi.unread("## A\n\n![F](https://up/1.png)\n", "## A\n\n![F](https://up/2.png)\n", "") == {}


@pytest.mark.skipif(not any(Path.home().glob(github_page.PLAYWRIGHT_BROWSERS)), reason="no browser to draw with")
def test_the_page_holds_drawn_formulas_and_names_one_that_is_not(tmp_path: Path) -> None:
    page, pdf = github_page.draw(f"<p>{INLINE}{INLINE.replace('$x$', '$a &amp;lt; b$')}</p>", "T", {}, tmp_path)
    assert page.read_text().count("<math ") == 2  # noqa: PLR2004 - both, the one with the API's twice-escaped sign included
    assert "<script" not in page.read_text()
    assert pdf.stat().st_size > 0
    with pytest.raises(github_page.PageError, match=r"1 formulas are not drawn.*\n.*badmacro"):
        github_page.draw(f"<p>{INLINE}{INLINE.replace('$x$', '$' + chr(92) + 'badmacro x$')}</p>", "T", {}, tmp_path)


@pytest.mark.skipif(not any(Path.home().glob(github_page.PLAYWRIGHT_BROWSERS)), reason="no browser to draw with")
def test_only_a_column_of_numbers_is_set_to_the_right_and_a_small_table_stays_whole(tmp_path: Path) -> None:
    """24 December 2026: "the tables look very ugly", of numbers on the left and a table cut by the page end with one row left over."""
    row = "<tr><td>Additive</td><td>\u22126.3 \u00b1 0.4</td><td>12%</td><td>3 of 5</td></tr>"
    table = "<table><thead><tr><th>Model</th><th>Change</th><th>Share</th><th>Seen</th></tr></thead><tbody>{}</tbody></table>"
    page, _ = github_page.draw(table.format(row) + table.format(row * (github_page.WHOLE_ROWS + 1)), "T", {}, tmp_path)
    shown = page.read_text()
    assert shown.count('<table class="whole">') == 1
    assert '<th class="number">Change</th><th class="number">Share</th><th>Seen</th>' in shown
    assert f"<td>Additive</td>{row[len('<tr><td>Additive</td>') : -len('<td>3 of 5</td></tr>')].replace('<td>', '<td class=\"number\">')}" in shown


def test_a_page_whose_script_drew_nothing_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    empty = tmp_path / "mathjax.js"
    empty.write_text("")
    monkeypatch.setattr(github_page, "mathjax", lambda: empty)
    with pytest.raises(github_page.PageError, match="1 formulas are not drawn"):
        github_page.draw(f"<p>{INLINE}</p>", "T", {}, tmp_path)


def test_the_guards_plugin_is_found_in_a_clone_and_in_an_installed_cache(tmp_path: Path) -> None:
    (tmp_path / "plugins/guards/hooks/lib").mkdir(parents=True)
    assert pi.guards_lib(tmp_path / "plugins/research-report") == tmp_path / "plugins/guards/hooks/lib"
    (tmp_path / "market/guards/0.2.2/hooks/lib").mkdir(parents=True)
    assert pi.guards_lib(tmp_path / "market/research-report/0.1.0") == tmp_path / "market/guards/0.2.2/hooks/lib"
    (tmp_path / "market/guards/0.10.0/hooks/lib").mkdir(parents=True)
    os.utime(tmp_path / "market/guards/0.10.0", (0, 0))  # the newer version, in the folder touched longer ago
    assert pi.guards_lib(tmp_path / "market/research-report/0.1.0") == tmp_path / "market/guards/0.10.0/hooks/lib"


def test_a_new_picture_the_owner_has_not_accepted_stops_the_note(tmp_path: Path) -> None:
    seen, new, records = tmp_path / "seen.png", tmp_path / "new.png", tmp_path / "records.py"
    seen.write_bytes(b"seen")
    new.write_bytes(b"new")
    records.write_text("import sys\nprint(sys.argv[2:])\nsys.exit(1)\n")  # says no to whatever it is asked
    uploaded = {pi.hashlib.sha256(b"seen").hexdigest(): "https://up/seen.png"}
    with pytest.raises(pi.NoteRefusedError, match="new.png") as refused:
        pi.refuse_unaccepted_pictures([seen, new], uploaded, records)
    assert "seen.png" not in str(refused.value)
    pi.refuse_unaccepted_pictures([seen], uploaded, records)  # nothing new in it
    records.write_text("")  # says yes
    pi.refuse_unaccepted_pictures([new], uploaded, records)


def test_a_note_that_lacks_what_was_agreed_is_refused(tmp_path: Path) -> None:
    """22 December 2026: a first page was handed over without the figures its owner had asked for."""
    check = tmp_path / "agreed_list.py"
    check.write_text("import sys\nprint('open:', sys.argv[1:])\nsys.exit('--new' in sys.argv)\n")
    note, posted, absent = tmp_path / "note.md", tmp_path / "posted.md", tmp_path / "absent.py"
    with pytest.raises(pi.NoteRefusedError, match="open: .*note.md.*--posted.*posted.md.*--new"):
        pi.refuse_unfinished(note, posted, new=True, agreed=check)
    pi.refuse_unfinished(note, posted, new=False, agreed=check)
    note.write_text("# T\n\n## 1. The error\n\n| Noise | A | B |\n|---|---|---|\n| little | 0.13 | 0.10 |\n| much | 0.49 | 0.56 |\n")
    posted.write_text("")
    with pytest.raises(pi.NoteRefusedError, match="1. The error"):  # where nobody keeps agreed lists, a result still needs its picture
        pi.refuse_unfinished(note, posted, new=True, agreed=absent)
    posted.write_text(note.read_text())
    pi.refuse_unfinished(note, posted, new=False, agreed=absent)


def test_a_link_to_a_data_file_stops_a_note_but_not_the_links_a_posted_page_has() -> None:
    """29 December 2026: a page sent its reader to ten files of numbers."""
    posted = "All cases: [all numbers](https://github.com/a/b/blob/1f/data/ranking.csv).\n"
    pi.refuse_data_links(posted, posted)
    pi.refuse_data_links("The file is `[x](data/a.csv)`, and [the script](https://github.com/a/b/blob/1f/fit.py).\n")
    pi.refuse_data_links("# T\n\nText.\n\n## References\n\n- Smith 2024, [the scores](https://zenodo.org/record/1/files/scores.csv)\n")  # the data of others
    with pytest.raises(pi.NoteRefusedError, match=r"drop the link:\n  data/a.CSV\n  https://h.org/b.json\?raw=1$"):
        pi.refuse_data_links(posted + "[a](data/a.CSV) and [b](https://h.org/b.json?raw=1)\n", posted)


def test_a_state_that_passes_stops_a_note_but_not_a_posted_paragraph() -> None:
    """29 December 2026: a note went on calling an old version "today's" after a new one was adopted."""
    posted = "Today's method finds 4 patterns on the news data, and one fit takes 9 minutes on two cores.\n\n"
    fine = 'Version 1.0 finds 8, `today` or not. "Grids are currently required", says the paper. A fit is running out of memory at the moment of the split.\n\n'
    pi.refuse_passing_words(posted.replace("9 minutes", "8 minutes") + fine + "## References\n\n- [Needs of today](https://h.org/a)\n", posted)
    with pytest.raises(pi.NoteRefusedError, match=r"(?s)the date.*It beats today's method\..*These fits are still running\.'$"):
        pi.refuse_passing_words(posted + "It beats today's method.\n\nThese fits are still running.\n", posted)


def test_results_told_in_text_alone_stop_a_note_but_not_a_posted_paragraph() -> None:
    values = "With 60 inputs it is 0.137 ± 0.004, the rival $0.124 \\pm 0.006$ and the other 21% ± 0.4."
    head = "# T\n\n**Answer.** " + values + "\n\n## Result\n\n"
    with pytest.raises(pi.NoteRefusedError, match="With 60 inputs"):
        pi.refuse_results_in_text(head + values + "\n")
    pi.refuse_results_in_text(head + values + "\n", posted=head + values + "\n")
    pi.refuse_results_in_text(head + values.replace("the rival", "a rival").replace("0.004", "0.005") + "\n", posted=head + values + "\n")  # corrected
    with pytest.raises(pi.NoteRefusedError, match="With 60 inputs"):
        pi.refuse_results_in_text(head + values + " Now 0.3 ± 0.1.\n", posted=head + values + "\n")  # one result more
    shown = "**Figure 2.** " + values + "\n\n| a |\n|---|\n| " + values + " |\n\nIt is 0.1 ± 0.01 and 0.2 ± 0.01.\n\n## 7. Limits\n\n" + values + "\n"
    pi.refuse_results_in_text(head + shown)  # the first page, a caption, a table, two values and the limits
    assert pi.results_in_text(head + shown, min_values=2) == ["It is 0.1 ± 0.01 and 0.2 ± 0.01."]


def test_a_note_without_results_gives_none_and_a_cut_keeps_the_formulas(tmp_path: Path) -> None:
    """29 December 2026: ten pages of tests in a note on an untrained model; eight posted notes had lost formulas."""
    with pytest.raises(pi.NoteRefusedError, match="header line"):
        pi.refuse_results_before_there_are_any("# T\n\nDerivation.\n\n## The model\n")
    pi.refuse_results_before_there_are_any("# Papers on T\n\nProject A. Results from the papers below, searched 21 December 2026.\n\n## Question\n")
    pi.refuse_results_before_there_are_any("# T\n\nResults from 5 trained runs.\n\n## Error\n\nIt is 0.1 ± 0.01.\n")
    early = "# T\n\nNo results yet.\n\n## The test problems\n\nThe example gives 12.4 ± 1.8.\n\n| a |\n|---|\n| 1 ± 2, 2 ± 3, 3 ± 4 |\n\n"
    pi.refuse_results_before_there_are_any(early)
    for result in ("It is 0.1 ± 0.01, 0.2 ± 0.01 and 0.3 ± 0.01.\n", "## Every problem tested\n"):
        with pytest.raises(pi.NoteRefusedError, match="gives results"):
            pi.refuse_results_before_there_are_any(early + result)
        pi.refuse_results_before_there_are_any(early + result, posted=early + result)
    loss, other, record = "$$\nL = a\n$$", "$$\nb = c\n$$", tmp_path / "gone.md"
    pi.refuse_dropped_formulas(f"{loss}\n\n$$\nb = d\n$$", f"{loss}\n\n{other}", record)  # changed, not fewer
    pi.refuse_dropped_formulas(f"{other}\n\nHere $L = a$.", f"{loss}\n\n{other}", record)  # moved into a sentence
    for _ in range(2):  # a second run finds the same line, still without a reason
        with pytest.raises(pi.NoteRefusedError, match="L = a"):
            pi.refuse_dropped_formulas(other, f"{loss}\n\n{other}", record)
    assert record.read_text() == "- $$ L = a $$ => \n"
    record.write_text("- $$ L = a $$ => wrong sign\n")
    pi.refuse_dropped_formulas(other, f"{loss}\n\n{other}", record)


def test_a_heading_nobody_judged_stops_a_note_but_not_a_correction(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """29 December 2026: the check of the headings was there, and a page went out without it."""
    monkeypatch.setattr(pi.check_headings, "RECORDS", tmp_path / "records")
    note = tmp_path / "n.md"
    note.write_text("# T\n\n## Question\n\n## Gain on rainy days\n\nText.\n")
    with pytest.raises(pi.NoteRefusedError, match="not judged yet: \"Gain"):
        pi.refuse_unjudged_headings(note, "")
    pi.refuse_unjudged_headings(note, posted=note.read_text())
    pi.check_headings.store(note, "T", {"Gain on rainy days": {"state": "clear"}})
    pi.refuse_unjudged_headings(note, "")


def test_a_form_nobody_reads_stops_a_note_but_not_a_correction() -> None:
    text = "# T\n\n## What are the ideas?\n\nText.\n"
    with pytest.raises(pi.NoteRefusedError, match="What are the ideas"):
        pi.refuse_unread_form(text, "")
    pi.refuse_unread_form(text.replace("Text", "Better text"), text)


def test_the_story_pages_of_a_project(tmp_path: Path) -> None:
    """A new note is linked from its story the day it is posted."""
    pages = tmp_path / "s.toml"
    pages.write_text('["o/r"]\nmethod = "https://example.org/1"\n')
    assert pi.story_pages("o/r", pages) == {"method": "https://example.org/1"}
    assert pi.story_pages("o/other", pages) == pi.story_pages("o/r", tmp_path / "absent.toml") == {}
    new, updated = (pi.story_reminders({"method": "https://example.org/1"}, issue) for issue in (None, 7))
    assert "link it" in new[0]
    assert "old copy of issue 7" in updated[0] and "notion_copies.py" in updated[0]
    assert pi.story_reminders({}, 7) == []
