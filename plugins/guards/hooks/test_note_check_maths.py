"""Tests for the maths and picture checks of lib/note_check.py, on what reached a reader on 20 and 22 December 2026.

Run: python3 -m pytest plugins/guards/hooks/test_note_check_maths.py -q   (under a second)
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import note_check as nc
from note_check import Kind

TABLE = "# T\n\n## Notation\n\n| Symbol | Meaning |\n|---|---|\n| $L$, $n$ | the score, and the rows |\n| $r_i$ | the error on row $i$ |\n\n"


def _kinds(text: str) -> list[Kind]:
    return [f.kind for f in nc.undrawable_maths(text) + nc.unreadable_maths(text)]


@pytest.mark.parametrize(
    ("maths", "kinds", "named"),
    [
        (r"$$" + "\nL = \\tfrac12 \\ln( 2\\pi e \\sum_{i=1}^n r_i^2 )\n$$", [Kind.UNDEFINED_SYMBOL], "$e$"),  # Euler's number, unnamed
        (r"The $\operatorname{Var}(r)$ here.", [Kind.UNDRAWN_MATHS], "operatorname"),
        ("$$\nL = r\\, n\n$$", [Kind.UNDRAWN_MATHS], r"\,"),
        ("$$\nL = r \\qquad n = 2\n$$", [Kind.JOINED_EQUATIONS], "own $$ block"),
        ("So $L = r_1 + r_2 + r_3 + r_4 + r_5 + r_6 + r_7$ holds.", [Kind.LONG_INLINE], "at most 20"),
        (r"$$" + "\nL = \\bar r + r_2\n$$", [Kind.UNDEFINED_SYMBOL], r"\bar r"),  # an accent makes another symbol
        ("Row $i$ has $r_i$, and $\\exp(-L/n)$, $\\text{for } r^T$, a price of \\$5 and `$z$` pass, as do $5 and a second at $10, or $5-$10.", [], ""),
    ],
)
def test_each_fault_is_found_and_a_sound_line_passes(maths: str, kinds: list[Kind], named: str) -> None:
    text = TABLE + "## Result\n\n" + maths + "\n"
    found = nc.undrawable_maths(text) + nc.unreadable_maths(text)
    assert [f.kind for f in found] == kinds
    assert all(named in f.detail and text.split("\n")[f.line - 1] for f in found)


def test_a_table_inside_a_section_holds_for_that_section_alone() -> None:
    local = "## 1. A\n\n| Symbol | Meaning |\n|---|---|\n| $w$ | a weight |\n\nWe use $w r_1$.\n\n"
    assert _kinds(TABLE + local) == []
    assert _kinds(TABLE + local + "## 2. B\n\nAgain $w r_1$.\n") == [Kind.UNDEFINED_SYMBOL]


@pytest.mark.parametrize(
    ("text", "missing"),
    [
        ("Rows $i$ of pattern $k$ have the noise variance $s^2$, and $n_k$ is the number of rows.\n\n$$\ns^2 n_k = i\n$$\n", []),
        ("$q$, the share of rows:\n\n$$\nq = 1\n$$\n\n## Next\n\nAgain $q$.\n", []),  # told once, it holds for what follows
        ("The chance $p_k(x)$ of class $k = 1, \\dots, K$ at the input $x \\in R$; the noise variance is $s^2 > 0$.\n\n$$\nK p + s^2 x\n$$\n", ["$R$"]),
        ("The share $q w$ of rows.\n\n$$\nq + w\n$$\n", ["$q$", "$w$"]),  # two symbols beside each other: neither is named
        ("## A\n\n$$\nq = 1\n$$\n\n## B\n\nThe share $q$ of rows.\n", ["$q$"]),  # told too late
    ],
)
def test_a_symbol_is_explained_in_words_before_it_is_used(text: str, missing: list[str]) -> None:
    assert [f.detail.split(" ")[0] for f in nc.unreadable_maths(text)] == missing
    assert nc.unreadable_maths("$$\nL = 1\n$$\n", shared="The loss $L$ of a row.") == []  # the overview of a set says it in words


def test_a_page_with_more_braces_than_github_draws_is_refused() -> None:
    assert nc.undrawable_maths("$r_{1}$ " * nc.GITHUB_MAX_BRACES_PAGE) == []
    assert [f.kind for f in nc.undrawable_maths("$r_{1}$ " * (nc.GITHUB_MAX_BRACES_PAGE + 1))] == [Kind.UNDRAWN_MATHS]


def test_a_working_note_is_held_to_its_tables_only_when_asked(tmp_path: Path) -> None:
    note = tmp_path / "n.md"
    note.write_text(TABLE + "The sum uses $q r_1$.\n")
    assert nc.check_note(str(note), figures=False) == []
    assert [f.kind for f in nc.check_note(str(note), figures=False, maths=True)] == [Kind.UNDEFINED_SYMBOL, Kind.SYMBOL_TABLE]


STEP = "| Class | Probability |\n|---|---|\n| 1 | 0.570 / 12.978 = **0.044** |\n| 2 | exp(2.051) / 12.978 = **0.599** |\n| Sum | 1 |\n\n"
GRID = "| Model | Error |\n|---|---|\n| A | 0.13 |\n\n"


@pytest.mark.parametrize(
    ("text", "kinds"),
    [
        ("# Why do they differ?\n\n## C3. Why the bars are good\n\n### 2. Is it better?\n\n", [Kind.QUESTION_HEADING] * 2),  # the title may ask; a clause is no name either
        ("## What are the **ideas?**\n\n```\n## Is this code?\n```\n", [Kind.QUESTION_HEADING]),
        ("# T\n\n" + GRID * 3, []),
        ("# T\n\n" + (STEP + GRID) * 3, []),  # the steps of a calculation are no results
        ("# T\n\n" + GRID * 3 + "<table><tr><td>1</td></tr></table>\n", [Kind.TOO_MANY_TABLES]),
        ("|a|b|\n|-|-|\n|1|2|\n\n" * 4, [Kind.TOO_MANY_TABLES]),
        ("|a|b|\n|-|-|\n|8/10 sets (mean = 0.13)|0.13 [0.11-0.15], p = 0.02|\n\n" * 4, [Kind.TOO_MANY_TABLES]),  # results, whatever signs stand in them
        ("## Which is best? (all cases)\n\n## The answer to \"Is it better?\"\n", [Kind.QUESTION_HEADING]),
        (TABLE, [Kind.SYMBOL_TABLE]),
        (TABLE.replace("| Symbol", "> | Notation").replace("\n|", "\n> |"), [Kind.SYMBOL_TABLE]),
    ],
)
def test_a_note_keeps_the_form_its_readers_read(text: str, kinds: list[Kind]) -> None:
    """24 December 2026: 20 tables, a table of symbols and nine headings that were questions; 29 December: "Where the formula of the steepness comes from. Is that a heading?" """
    assert [f.kind for f in nc.unread_form(text)] == kinds
    assert nc.unread_form(text, posted=text) == []  # a correction of what its readers have
    assert Kind.TOO_MANY_TABLES in [f.kind for f in nc.unread_form(text + GRID * 4, posted=text)]  # but no more of it


ROWS = "| Noise | A | B |\n|---|---|---|\n| little | 0.13 | 95% |\n| much | **0.49 \u00b1 0.02** | 7 |\n"
PICTURE = "![the error](https://example.org/error.png)\n\n"


@pytest.mark.parametrize(
    ("body", "bare"),
    [
        ("## 5. Is it better?\n\n" + ROWS, True),
        ("## 5. Is it better?\n\n" + PICTURE + ROWS, False),
        ("## 5. Is it better?\n\n" + ROWS + "\n" + PICTURE, True),  # the table opens it, not the picture
        ("## 5. Is it better?\n\n" + "- it falls from 0.49 to 0.13 and 0.10\n" * 4, True),  # the table written as sentences
        ("## Answer\n\n" + "- it falls from 0.49 to 0.13 and 0.10\n" * 4, False),
        ("## 5. Is it better?\n\n![the error [%]](https://example.org/error.png)\n\n" + ROWS, False),
        ("## 5. Is it better?\n\n![the error][one]\n\n" + ROWS, False),
        ("## 5. Is it better?\n\n" + "".join(f"  > {row}\n" for row in ROWS.splitlines()), True),  # a table in a quote
        ("## 5. Is it better?\n\n<table><tr><td>much</td><td>0.49</td><td>3.2 ms</td><td>[0.1, 0.3]</td></tr></table>\n", True),
        ("## 9. All numbers\n\n" + ROWS, False),
        ("## 5. The softmax\n\n" + STEP * 3, False),
        ("## 5. The softmax\n\n" + STEP + ROWS, True),
        ("No results yet.\n\n## 5. The softmax\n\n" + ROWS, False),
        ("## 1. What do we compare?\n\n" + ROWS, False),
        ("## 5. The rows\n\n| Row | Comes from |\n|---|---|\n| 1 | the network |\n| 2 | 10 inputs of it |\n", False),
        (ROWS, True),  # above the first heading
    ],
)
def test_a_result_opens_with_its_picture(body: str, bare: bool) -> None:
    """22 December 2026: four sections of tables after two figures; "is this our standard?" """
    found = nc.unpictured_results("n.md", "# T\n\n" + body)
    assert bool(found) == bare
    assert not found or found[0].detail in (*body.split("\n")[0].split("## "), "above the first heading")
    assert nc.unpictured_results("n.md", "# T\n\n" + body, posted=body.replace("## 5.", "## 4.")) == []  # a correction of what its readers have, a section put in before it


def test_first_person_is_found_in_prose_alone_and_a_posted_note_keeps_its_voice() -> None:
    text = 'Our multiplier links the frames.\n\nThe owner wrote "can we do better", see [the page](https://x.org/we/our).\n\n`we` and $we$ are no prose.\n'
    assert [(f.kind, f.line) for f in nc.first_person(text)] == [(Kind.FIRST_PERSON, 1)]
    assert nc.first_person(text, posted="We trained it.") == []
