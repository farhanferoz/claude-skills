"""Tests for check_quotes: each rule refuses the note shape that broke on 8 Dec 2026 and lets the corrected shape through.

Run: python3 -m pytest scripts/test_check_quotes.py -q   (from the skill folder; under a second)
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_quotes import main
from fetch_paper import Route

FILLER = " ".join(f"word{i}" for i in range(400))  # pushes the method text past the opening share
ALPHA_LAYOUT = (
    "Gated Experts\nAbstract. We propose a gate trained by penalties on the load. Each expert sees only its own rows.\n1 Introduction\n"
    + FILLER
    + "\n3 Method\nThe gate is trained by the cross-en-\ntropy of the ﬁnal output   plus a load term weighted by hand.\nEach expert sees only its own rows.\n"
)
ALPHA_PLAIN = ALPHA_LAYOUT.replace("cross-en-\ntropy", "cross­entropy")
BETA = "Abstract. A mixture of regressions.\n" + FILLER + "\n2 Model\nEach component has its own noise level with a gamma prior on it.\n"


@pytest.fixture
def papers(tmp_path: Path) -> Path:
    root = tmp_path / "papers"
    (root / "alpha").mkdir(parents=True)
    (root / "beta").mkdir()
    (root / "alpha" / "alpha.txt").write_text(ALPHA_LAYOUT)
    (root / "alpha" / "alpha_raw.txt").write_text(ALPHA_PLAIN)
    (root / "beta" / "beta.txt").write_text(BETA)
    (root / "gamma").mkdir()  # searched for on every route, no text
    (root / "gamma" / "fetch.json").write_text(json.dumps({"author": "Gamma", "text": "", "routes": dict.fromkeys(Route, "done")}))
    return root


def check(tmp_path: Path, papers: Path, note: str, capsys: pytest.CaptureFixture[str], *extra: str) -> tuple[int, str]:
    path = tmp_path / "note.md"
    path.write_text(note)
    code = main([str(path), "--papers", str(papers), *extra])
    return code, capsys.readouterr().out


SECTION = "## 1. Alpha 2020; folder `alpha`\nSections read: all.\n"
METHOD_QUOTE = '"The gate is trained by the cross-entropy of the final output plus a load term"'
BETA_QUOTE = '"Each component has its own noise level with a gamma prior"'
UNREAD = "## 2. Gamma 2019; folder `gamma` NOT READ IN FULL\nNot read because: download failed (403), no author copy.\nTitle as listed: Single-pass gating of experts.\n"


def test_paper_section_quotes_word_for_word_from_its_own_paper_past_the_opening(tmp_path, papers, capsys):
    good = SECTION + f"Q1. {METHOD_QUOTE} [p. 3].\nMy reading (not the paper's words): not principled, the load term is weighted by hand.\n"
    assert check(tmp_path, papers, good, capsys)[0] == 0  # hyphen split, soft hyphen, ligature and spaces all differ from the quote
    code, out = check(tmp_path, papers, good.replace("final output", "last output"), capsys)
    assert code == 1 and "MISSING" in out
    code, out = check(tmp_path, papers, SECTION + f"Q3. {BETA_QUOTE} principled.\n", capsys)
    assert code == 1 and "not in the text of `alpha` (found in beta)" in out
    abstract_only = SECTION + 'Q1. "We propose a gate trained by penalties on the load" [p. 1].\n'
    assert check(tmp_path, papers, abstract_only, capsys)[0] == 0  # flagged OPENING, but no verdict rests on it
    code, out = check(tmp_path, papers, abstract_only + "My reading (not the paper's words): not principled.\n", capsys)
    assert code == 1 and "no quote from past the opening" in out
    repeated = SECTION + 'Q1. "Each expert sees only its own rows" [p. 3]; principled.\n'  # also in the abstract: the method copy counts
    assert check(tmp_path, papers, repeated, capsys)[0] == 0
    code, out = check(tmp_path, papers, good.replace("folder `alpha`", "folder `gamma`"), capsys)
    assert code == 1 and "folder `gamma` has no .txt" in out
    made_up = '"' + " ".join(["the gate is trained by the cross-entropy"] * 20) + '"'  # longer than any sentence the paper has
    code, out = check(tmp_path, papers, f"Notes: {made_up}.\n", capsys)
    assert code == 1 and "MISSING" in out


def test_ellipsis_fragments_must_come_from_one_paper_in_order(tmp_path, papers, capsys):
    one_paper = '"The gate is trained by the ... plus a load term weighted by hand"'
    two_papers = '"The gate is trained by the ... with a gamma prior on it"'
    reversed_order = '"plus a load term weighted by hand ... The gate is trained by the"'
    word_inserted = '"The gate is trained by the ... not ... plus a load term weighted by hand"'
    assert check(tmp_path, papers, f"Notes: {one_paper}.\n", capsys)[0] == 0
    for spliced in (two_papers, reversed_order, word_inserted):
        code, out = check(tmp_path, papers, f"Notes: {spliced}.\n", capsys)
        assert code == 1 and "MISSING" in out


def test_unread_paper_gets_no_verdict(tmp_path, papers, capsys):
    assert check(tmp_path, papers, UNREAD, capsys)[0] == 0  # 'failed' on the reason line and 'Single-pass' in the title are no verdicts
    code, out = check(tmp_path, papers, UNREAD + "Looks promising from the abstract.\n", capsys)
    assert code == 1 and "carries verdict words" in out
    read = SECTION + f"Q1. {METHOD_QUOTE} [p. 3].\n"
    for unread, refusal in [
        (UNREAD + "My reading (not the paper's words): keep it.\n", "carries verdict words"),
        (UNREAD.replace("NOT READ IN FULL", "not read in full") + "Looks promising.\n", "carries verdict words"),
        (UNREAD.replace("no author copy", "looks promising, keep"), "carries verdict words"),
        (UNREAD.replace("download failed (403), no author copy", "the method fails on overlap"), "carries verdict words"),
        (UNREAD.replace("2019;", "2019 (promising, keep);"), "carries verdict words"),
        ("## 2. Gamma 2019, gating by size\nMy reading (not the paper's words): promising, keep it.\n", "is about one paper"),
        ("## 2. Beta 2018; folder `beta` NOT READ IN FULL\nNot read because: paywalled.\n## Across the papers\nMy reading: `beta` is promising.\n", "on a paper marked"),
    ]:
        code, out = check(tmp_path, papers, read + unread, capsys)
        assert code == 1 and refusal in out, unread
    code, out = check(tmp_path, papers, "## 2. Gamma 2019, gating by size\nMy reading: keep it.\n" + read, capsys)
    assert code == 1 and "is about one paper" in out  # the unmarked paper heading on the note's first line


def test_screen_rows_quote_their_own_paper_and_inference_needs_read_papers(tmp_path, papers, capsys):
    header = "| paper | verdict | quote it rests on |\n|---|---|---|\n"
    assert check(tmp_path, papers, header + f"| A (`alpha`) | drop | {METHOD_QUOTE} [p. 3] |\n", capsys)[0] == 0
    for row, refusal in [
        ("| A (`alpha`) | keep | (from the abstract) |", "no quote from past the opening of `alpha`"),
        (f"| A (`alpha`) | try | {BETA_QUOTE} [p. 2] |", "no quote from past the opening of `alpha`"),
        (f"| A | drop | {METHOD_QUOTE} [p. 3] |", "names no paper folder"),
        (f"| B (`beta`), like `alpha` | drop | {METHOD_QUOTE} [p. 3] |", "no quote from past the opening of `beta`"),
    ]:
        code, out = check(tmp_path, papers, header + row + "\n", capsys)
        assert code == 1 and refusal in out, row
    inference = "## Across the papers\nMy reading (not the papers' words):\n1. Idea A should be dropped.\n"
    code, out = check(tmp_path, papers, inference, capsys)
    assert code == 1 and "line 3: line with verdict words" in out  # no read paper behind the inference
    read = SECTION + f"Q1. {METHOD_QUOTE} [p. 3].\n"
    assert check(tmp_path, papers, read + inference, capsys)[0] == 0
    code, out = check(tmp_path, papers, read + inference + header + "| B (`beta`) | keep | |\n", capsys)
    assert code == 1 and "no quote from past the opening of `beta`" in out  # a table under 'My reading' is still checked
    code, out = check(tmp_path, papers, header + "| A (`alpha`) | suitable | (from the abstract) |\n", capsys)
    assert code == 1 and "no quote from past the opening of `alpha`" in out  # in a verdict table every row needs its quote


def test_verdict_table_quotes_must_come_from_a_checked_note(tmp_path, papers, capsys):
    note = tmp_path / "strand.md"
    note.write_text(SECTION + f"Q1. {METHOD_QUOTE} [p. 3].\n")
    screen = "| paper | verdict | quote |\n|---|---|---|\n| A (`alpha`) | drop | {} |\n"
    assert check(tmp_path, papers, screen.format(METHOD_QUOTE), capsys, "--notes", str(note))[0] == 0
    note.write_text(SECTION + f"Q1. {METHOD_QUOTE} [p. 3]. In Sec. 3 each expert sees only its own rows.\n")
    code, out = check(tmp_path, papers, screen.format('"Each expert sees only its own rows"'), capsys, "--notes", str(note))
    assert code == 1 and "not in any checked note" in out  # the words are in the note's prose, not in one of its quotes
    note.write_text(SECTION + f"Q1. {METHOD_QUOTE.replace('final', 'last')} [p. 3].\n")
    code, out = check(tmp_path, papers, screen.format(METHOD_QUOTE), capsys, "--notes", str(note))
    assert code == 1 and "REFUSED by this check" in out  # a note that fails the check is no source
