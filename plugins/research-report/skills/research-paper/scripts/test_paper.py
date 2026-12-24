"""One test for each thing paper.py refuses, on a small made-up paper that passes."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bibliography
import library
import paper as p
import wording

TEXT = """# Outline

Our model needs 3.1 seconds on the large grid, and the rival model 12.5 seconds.

On the small grid our error is 4% higher. A second sentence.
"""
CONFIG = """
title = "T"
authors = ["Ann Example"]
text = "outline.md"
claims = "claims.toml"
rows = "rows.toml"
kinds = ["cost", "spatial"]
[[message]]
id = 1
says = "Fast"
[[page]]
name = "messages"
stage = 2
path = "messages.md"
[[page]]
name = "outline"
stage = 3
path = "outline.md"
"""
CLAIMS = """
[[claim]]
id = "cost"
message = 1
kind = "cost"
says = "3.1 seconds on the large grid, and the rival model 12.5 seconds"
source = "data.csv"
find = "large,ours"
against = "large,rival"
[[claim]]
id = "worse"
message = 1
kind = "spatial"
says = "our error is 4% higher"
source = "data.csv"
find = "small,ours"
weak = true
size = "s"
cause = "c"
mend = "m"
"""
ROWS = """
[systems]
large = "L"
small = "S"
[models]
ours = "O"
rival = "R"
[[source]]
path = "*.csv"
system = "system"
model = "model"
"""
DATA = "system,model,value\nlarge,ours,3.14\nlarge,rival,12.48\nsmall,ours,0.0402\nlarge,other,9\n"


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    for name, text in {"outline.md": TEXT, "messages.md": "m\n", "paper.toml": CONFIG, "claims.toml": CLAIMS, "rows.toml": ROWS, "data.csv": DATA}.items():
        (tmp_path / name).write_text(text)
    return tmp_path


def change(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))


def load(folder: Path) -> p.Paper:
    return p.Paper(folder, folder / "settings.toml")


def refused(folder: Path) -> str:
    return "\n".join(p.check(load(folder)).refused)


def test_a_sound_paper_passes_and_says_what_it_did_not_check(folder: Path) -> None:
    report = p.check(load(folder))
    assert report.refused == []
    assert any("no library" in x for x in report.not_checked)


@pytest.mark.parametrize(
    ("file", "old", "new", "expected"),
    [
        ("data.csv", "large,ours,3.14", "large,ours,3.94", "it says 3.1, its row does not"),
        ("data.csv", "large,rival,12.48\n", "", "no longer holds “large,rival”"),
        ("outline.md", "12.5 seconds", "12.5 s", "the paper no longer says"),
        ("claims.toml", 'find = "large,ours"', 'find = "large"', "name the one"),
        ("claims.toml", 'against = "large,rival"', 'against = ["large,rival", "large,third"]', "no longer holds “large,third”"),
        ("claims.toml", "large,rival", "large,other", "rests on the model other"),
        ("rows.toml", "*.csv", "other/*.csv", "none of the paper's results"),
        ("outline.md", "On the small grid our error is 4% higher.", "", "weak result worse is left out"),
        ("claims.toml", 'cause = "c"\n', "", "has no cause"),
        ("claims.toml", 'mend = "m"', 'mend = "m"\ndropped = "take it out"', "names no claim"),
        ("outline.md", "A second sentence.", "TODO", "placeholder"),
    ],
)
def test_check_refuses(folder: Path, file: str, old: str, new: str, expected: str) -> None:
    change(folder / file, old, new)
    assert expected in refused(folder)


def test_a_pattern_of_the_authors_library_is_refused_and_an_allowed_phrase_is_not(folder: Path) -> None:
    library.init_library(folder / "lib", "Ann Example", settings_path=folder / "settings.toml")
    with (folder / "lib/authors/ann-example/author.toml").open("a") as f:
        f.write("[[refuse]]\npattern = '\\b(?:three|two) of (?:three|five)\\b'\nwhy = \"no tally\"\nallow = [\"two of three parts\"]\n")
    change(folder / "outline.md", "A second sentence.", "It has two of three parts. It wins on three of five systems.")
    found = p.check(load(folder)).refused
    assert len(found) == 1
    assert "no tally" in found[0]
    assert "three of five" in found[0]


def test_a_number_that_names_a_thing_and_a_phrase_this_paper_allows_are_not_refused(folder: Path) -> None:
    change(folder / "outline.md", "our error is 4% higher", "over the 90% interval our error is 4% higher")
    change(folder / "claims.toml", "our error is 4% higher", "over the 90% interval our error is 4% higher")
    (folder / "paper.toml").write_text(CONFIG + '[[refuse]]\nphrase = "second sentence"\nwhy = "w"\n')
    assert "it says 90" in refused(folder)
    assert "second sentence" in refused(folder)
    change(folder / "claims.toml", 'size = "s"', 'size = "s"\nnames = ["90%"]')
    with (folder / "paper.toml").open("a") as f:
        f.write('[[allow]]\nphrase = "a second sentence"\nwhy = "w"\n')
    assert refused(folder) == ""


def test_cells_of_a_csv_are_not_read_as_one_number(folder: Path) -> None:
    change(folder / "data.csv", "large,rival,12.48", "large,rival,64,125.0")
    assert "it says 12.5" in refused(folder)
    change(folder / "data.csv", "large,rival,64,125.0", "large,rival,0.7,12.5,100.0")
    assert refused(folder) == ""


def test_what_belongs_to_another_paper_is_refused(folder: Path) -> None:
    (folder / "paper.toml").write_text(CONFIG + '[[silent]]\nwords = ["second sentence"]\nwhy = "another paper"\n')
    assert "is not said in this paper" in refused(folder)


@pytest.mark.parametrize(
    ("printed", "expected"),
    [
        ("body\fmore\f\fReferences\nAnn Example", "3 pages"),
        ("by Ann\n Example\fReferences", "is named"),
        # two columns, numbered lines and a running head: the heading shares its line with the other column
        ("Head\n1  body\fHead\n2  more\fHead\n3   References          Other, B. A paper.\n4\n5   Writer, A.", "2 pages"),
    ],
)
def test_too_many_pages_and_a_name_under_blind_review_are_refused(folder: Path, monkeypatch: pytest.MonkeyPatch, printed: str, expected: str) -> None:
    (folder / "paper.toml").write_text('pdf = "o.pdf"\nvenue = "v.toml"\n' + CONFIG)
    (folder / "v.toml").write_text('name = "V"\npages = 1\nblind = true\n')
    (folder / "o.pdf").touch()
    monkeypatch.setattr(p, "pdf_text", lambda _: printed.replace("\f\f", "\f x \f"))
    found = p.check(load(folder)).refused
    assert len(found) == 1
    assert expected in found[0]


def test_a_changed_claim_stays_lapsed_until_a_reader_quotes_its_new_words(folder: Path) -> None:
    report = folder / "read.md"
    report.write_text("“our error is 4% higher” rests on row 4.")
    p.clear(load(folder), ["worse"], report)
    assert refused(folder) == ""
    for file in ("outline.md", "claims.toml"):
        change(folder / file, "our error is 4% higher", "our error is only 4% higher")
    assert "changed after a reader cleared it" in refused(folder)
    with pytest.raises(p.PaperError, match="does not quote"):
        p.clear(load(folder), ["worse"], report)
    report.write_text("“our error is only 4% higher”: too weak a word.")
    p.clear(load(folder), ["worse"], report)
    assert refused(folder) == ""


def test_a_page_waits_for_the_page_before_it_and_a_later_change_shows(folder: Path) -> None:
    with pytest.raises(p.PaperError, match="not agreed: messages"):
        p.agree(load(folder), "outline", "yes", [])
    p.agree(load(folder), "messages", "yes", ["move this"])
    p.agree(load(folder), "outline", "fine", [])
    assert "condition 1, open: move this" in p.status(load(folder))
    p.condition_done(load(folder), "messages", 1)
    change(folder / "outline.md", "A second sentence.", "Another.")
    shown = p.status(load(folder))
    assert "open: move this" not in shown
    assert "outline: CHANGED" in shown
    assert "-On the small grid our error is 4% higher. A second sentence." in p.page_diff(load(folder), "outline")


def test_numbers_without_a_claim_holes_and_stale_figures_are_shown_not_refused(folder: Path) -> None:
    (folder / "paper.toml").write_text(CONFIG + '[[made]]\npath = "messages.md"\nscript = "data.csv"\n')
    os.utime(folder / "messages.md", (1, 1))
    change(folder / "outline.md", "A second sentence.", "It has 77 parts.\n\n| a | 5 |\n| b | c |\n\nAnd 88 more.")
    report = p.check(load(folder))
    assert report.refused == []
    assert any("77 parts" in x for x in report.listed)
    assert any("table row without a claim: “| a | 5 |”" in x for x in report.listed)
    assert "in all 2 number(s) of the prose and 1 row(s) of tables without a claim" in report.listed
    assert any("stale" in x for x in report.listed)
    change(folder / "claims.toml", 'kind = "spatial"', 'kind = "cost"')
    assert "1. Fast | 2 | HOLE" in p.grid(load(folder))


@pytest.mark.parametrize(
    ("said", "row", "same"),
    [
        ("12%", "0.118", True), ("lower by 0.3", "-0.31", True), ("6.1", "6.05", True),
        ("980", "986.8", False), ("990", "986.8", True), ("0.31", "0.3", False), ("1,000", "1024", True), ("$1.2\\times 10^{-3}$", "0.00118", True),
        ("three", "3", True), ("0.92", "0.90", False), ("12%", "0.131", False), ("1.2e-3", "0.0118", False), ("4%", "0.4", False),
    ],
)  # fmt: skip
def test_a_number_is_matched_however_it_is_written(said: str, row: str, same: bool) -> None:
    (number,) = wording.numbers(wording.flat(said))
    assert wording.shown_by(number, row) is same


LISTS = p.read_toml(p.ASSETS / "word_lists.toml", "")
OLD = "The error may fall by 3 % in 12 s \\citep{a}, see Figure 2, for $x_t$."


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("3 %", "4 %", "number or unit gone: 3 %"),
        ("12 s", "12 hours", "number or unit added: 12 hours"),
        ("\\citep{a}", "\\citep{b}", "citation gone: a"),
        ("Figure 2", "Figure 3", "cross-reference gone: Figure 2"),
        ("$x_t$", "$x_s$", "symbol gone: x_t"),
    ],
)
def test_compare_refuses_a_changed(old: str, new: str, expected: str) -> None:
    assert f"{expected} (x1)" in wording.compare(OLD, OLD.replace(old, new), LISTS, [], 12).refused


def test_compare_lists_a_changed_hedge_and_an_added_cause_and_refuses_a_copied_run() -> None:
    found = wording.compare(OLD, OLD.replace("may fall", "falls due to this"), LISTS, [], 12)
    assert found.refused == []
    assert {"hedge gone: may (x1)", "cause added: due to (x1)"} <= set(found.listed)
    run = "we sample the space from the prior and keep"
    past = [("p1", f"There {run} going.")]
    assert wording.compare("a", f"Here {run} on.", LISTS, past, 9).refused == [f"copied from p1: “{run}”"]
    assert wording.compare(f"So {run}.", f"Here {run} on.", LISTS, past, 9).refused == []


BIB = """@article{good, title={{A Long Enough} Title: With a Subtitle}, author={M{\\"u}ller, Jo and Ann Example}, year=2020, doi={10.1000/good}}
@misc{mixed, title={Another Work Altogether}, author={Else, Some}, year={2021}, eprint={2001.00001}, archivePrefix={arXiv}}
@article{lost, title={Nobody Knows It}, author={A. B.}, year={1999}}"""
CROSSREF = {"message": {"title": ["A long enough title"], "author": [{"family": "Müller"}, {"family": "Example"}], "issued": {"date-parts": [[2020]]}}}
ATOM = (
    '<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2001.00001v2</id><title>The Real Work</title>'
    "<published>2020-01-01T00:00:00Z</published><author><name>Some Else</name></author></entry></feed>"
)


def test_refs_refuses_an_entry_made_of_two_works_and_shows_what_it_could_not_check() -> None:
    def get(address: str, _: str) -> bytes:
        return (json.dumps(CROSSREF) if "crossref" in address else ATOM if "arxiv" in address else '{"results": []}').encode()

    found = {f.key: f for f in bibliography.check(BIB, get)}
    assert found["good"].verdict == bibliography.Verdict.AGREES
    assert found["mixed"].verdict == bibliography.Verdict.REFUSED
    assert "The Real Work" in found["mixed"].why
    assert found["lost"].verdict == bibliography.Verdict.NOT_CHECKED
    wrong = {f.key: f for f in bibliography.check(BIB.replace("Ann Example", "Bob Stranger").replace("2020", "2015"), get)}["good"]
    assert "stranger" in wrong.why
    assert "the year is 2015" in wrong.why

    def down(address: str, _: str) -> bytes:
        raise urllib.error.URLError("down")

    assert {f.verdict for f in bibliography.check(BIB, down)} == {bibliography.Verdict.NOT_CHECKED}


def test_skeleton_gives_first_sentences_only() -> None:
    text = "# One\nA model of Smith et al. is used at 0.5 K. Then more.\n\nSecond paragraph\nhere. More."
    assert p.skeleton(text) == "ONE\n- A model of Smith et al. is used at 0.5 K.\n- Second paragraph here."
    latex = (
        "\\section{Two}\n\\label{sec:two}\n\n% a remark\n\\textbf{Late.}\nThe loss is\n\\begin{equation}\n a = b ,\n\\end{equation}\nwhere b is known. More.\n\n"
        "\\begin{equation}\n c\n\\end{equation}\n\n\\paragraph{Early.} It rises. More.\n\n\\clearpage \\appendix"
    )
    assert p.skeleton(latex) == "TWO\n- [Late] The loss is where b is known.\n- [Early] It rises."


def test_status_asks_for_the_venue_and_the_writing_style_until_both_are_there(folder: Path) -> None:
    asked = p.status(load(folder))
    assert "VENUE: not chosen" in asked and "WRITING STYLE: the skill's default" in asked
    settings = folder / "settings.toml"
    library.init_library(folder / "lib", "Ann Example", consent="given", settings_path=settings)
    (folder / "mail.txt").write_text("We looked at the lamp.\n")
    library.add_local(library.load_settings(settings), folder / "mail.txt", library.Paper("mail", "Mail", 2026, "own"))
    (folder / "v.toml").write_text('name = "V 2027"\npages = 8\nstyle = "https://v.org/style.zip"\n')
    change(folder / "paper.toml", 'title = "T"', 'title = "T"\nvenue = "v.toml"\nvoice = "ann-example"\ntemplate = "style"')
    assert "V 2027; pages 8; blind unknown" in (said := p.status(load(folder))) and "NO TEMPLATE HERE: fetch https://v.org/style.zip" in said
    assert "WRITING STYLE: ann-example, 1 papers and samples" in said
    (folder / "style").mkdir()
    assert "template in style" in p.status(load(folder))


def test_status_shows_the_open_questions_and_a_day_that_has_passed(folder: Path) -> None:
    assert "OPEN: who is the reader?" in p.status(load(folder)) and "no dates" in p.status(load(folder))
    dates = '''title = "T"
reader = "a physicist"
limits = "none"
runs = "none"
edited_in = "Word"
date = [{by = 2099-01-02, what = "hand in"}, {by = 2020-01-01, what = "accounts"}, {by = 2020-01-01, what = "search", done = true}]'''
    change(folder / "paper.toml", 'title = "T"', dates)
    said = p.status(load(folder))
    assert "2020-01-01 PASSED: accounts\n  2099-01-02: hand in" in said and "OPEN:" not in said and "search" not in said
