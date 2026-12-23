"""Tests for explainer_agreement: each refusal is a step that was skipped on the two-stage page (2 Dec 2026).

Run: python3 -m pytest scripts/test_explainer_agreement.py -q   (from the skill folder; under a second)
"""

import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))
from explainer_agreement import Agreement, AgreementError, agreement_table, check_agreement, quantity_names, standard_page  # noqa: E402

OBJECTIVES = (
    "## Objectives\n\n| # | Objective | Owner's words | Section | Picture |\n|---|---|---|---|---|\n"
    '| 1 | Show the toys | "start with description of toy" | toys | three panels |\n'
    '| 2 | Show the curves | "show the probability curves" | curves | one panel per toy |\n'
    '| 3 | Compare with a fourth model | "what about boosted trees" | not shown: no stored runs | |\n\n'
)
HEAD = "## Accepted by the owner\n\n| What | Owner's words | Time (UTC) |\n|---|---|---|\n"
UNSKETCHED = HEAD + '| objectives 1-2 | "1 and 2 approved" | 2026-12-02 10:50 |\n'
AGREED = UNSKETCHED + '| toys sketch | "yes, that picture" | 2026-12-02 10:55 |\n'


def agreement(tmp_path: Path, text: str) -> Agreement:
    path = tmp_path / "objectives.md"
    path.write_text("# Page objectives\n\n" + text)
    return Agreement.load(path)


def test_a_page_with_agreed_objectives_and_one_waiting_section_is_allowed(tmp_path: Path) -> None:
    check_agreement(["toys"], agreement(tmp_path, OBJECTIVES + AGREED))


def test_no_objectives_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(AgreementError, match="does not exist"):
        Agreement.load(tmp_path / "missing.md")


@pytest.mark.parametrize(
    ("text", "says"),
    [
        (OBJECTIVES + HEAD, "section 'toys' serves objective 1, which the owner has not accepted"),
        (AGREED, "no rows"),
        (OBJECTIVES + UNSKETCHED, "section 'toys': the owner has not accepted its sketch"),
        (OBJECTIVES.replace('"start with description of toy"', "the toys") + AGREED, "objective 1: no quoted words"),
        (OBJECTIVES.replace("| toys |", "| |") + AGREED, "objective 1: name the section"),
        (OBJECTIVES.replace("not shown: no stored runs", "not shown:") + AGREED, "objective 3: name the section"),
        (OBJECTIVES + HEAD + "| objectives 1-2 | fine | 2026-12-02 10:50 |\n", "'objectives 1-2' is marked accepted without"),
        (
            OBJECTIVES + AGREED + '| toyz | "good" | 2026-12-02 12:10 |\n',
            "'toyz' is marked accepted but is not a section",
        ),
    ],
)
def test_an_agreement_that_is_not_complete_is_refused_and_named(tmp_path: Path, text: str, says: str) -> None:
    with pytest.raises(AgreementError, match=says):
        check_agreement(["toys"], agreement(tmp_path, text))


def test_a_section_that_serves_no_objective_is_refused(tmp_path: Path) -> None:
    with pytest.raises(AgreementError, match="section 'extra' serves no objective"):
        check_agreement(["extra"], agreement(tmp_path, OBJECTIVES + AGREED))


def test_a_second_section_waits_until_the_first_is_accepted(tmp_path: Path) -> None:
    with pytest.raises(AgreementError, match="toys, curves all wait for the owner"):
        check_agreement(["toys", "curves"], agreement(tmp_path, OBJECTIVES + AGREED))
    accepted = OBJECTIVES + AGREED + '| toys | "good, go on" | 2026-12-02 12:10 |\n| curves sketch | "yes" | 2026-12-02 12:12 |\n'
    check_agreement(["toys", "curves"], agreement(tmp_path, accepted))
    assert '"good, go on" (2026-12-02 12:10)' in agreement_table(["toys", "curves"], agreement(tmp_path, accepted))


def test_the_table_shows_what_is_waiting_and_what_is_not_shown(tmp_path: Path) -> None:
    table = agreement_table(["toys"], agreement(tmp_path, OBJECTIVES + AGREED))
    assert "toys                         WAITING for the owner" in table
    assert "not shown (no stored runs)" in table




ABSENCE = "## Reviewed in the owner's absence\n\n| What | Adjudication | Owner's words handing over the review | Said (UTC) | Until (UTC) |\n|---|---|---|---|---|\n"
HANDED = '"also adjudicate the demo. Individual parts as well."'
NIGHT, MORNING = datetime(2026, 12, 10, 22, 0, tzinfo=UTC), datetime(2026, 12, 11, 9, 0, tzinfo=UTC)


def report(section: str, recommendation: str = "ship") -> str:
    """An adjudication report on `section`, ending on its recommendation."""
    return f"Task: adjudicate section {section}\n- **Recommendation**: {recommendation}\n"


def absent(tmp_path: Path, what: str, body: str | None = None, words: str = HANDED) -> str:
    """One row of the absence table; its report (`body`, default a `ship` on the row's section, "" for none) is written beside the agreement."""
    path = tmp_path / f"adjudication_{what.replace(' ', '_')}.md"
    body = report(what.removesuffix(" sketch")) if body is None else body
    if body:
        path.write_text(body)
    return f"| {what} | {path.name} | {words} | 2026-12-10 18:55 | 2026-12-11 08:00 |\n"


def test_a_section_reviewed_in_the_owners_absence_clears_the_next_until_its_end_and_is_printed_as_not_accepted(tmp_path: Path) -> None:
    text = OBJECTIVES + AGREED + "\n" + ABSENCE + absent(tmp_path, "toys") + absent(tmp_path, "curves sketch")
    check_agreement(["toys", "curves"], agreement(tmp_path, text), NIGHT)
    table = agreement_table(["toys", "curves"], agreement(tmp_path, text))
    assert "toys                         NOT ACCEPTED BY THE OWNER: reviewed in their absence, ship" in table
    assert agreement(tmp_path, text).not_accepted_lines() == ["sections toys: reviewed in the owner's absence, NOT ACCEPTED by the owner"]
    both = OBJECTIVES + AGREED + "\n" + ABSENCE + absent(tmp_path, "toys") + absent(tmp_path, "curves")
    assert agreement(tmp_path, both).not_accepted_lines(["curves", "toys"]) == ["sections curves, toys: reviewed in the owner's absence, NOT ACCEPTED by the owner"]
    assert "curves                       WAITING for the owner" in table
    morning = OBJECTIVES + AGREED + '| toys | "good" | 2026-12-11 08:30 |\n' + "\n" + ABSENCE + absent(tmp_path, "curves sketch")
    with pytest.raises(AgreementError, match="section 'curves': the owner has not accepted its sketch"):
        check_agreement(["toys", "curves"], agreement(tmp_path, morning), MORNING)


@pytest.mark.parametrize(
    ("change", "now", "says"),
    [
        ({"body": report("toys", "fix-first: the legend")}, NIGHT, "toys, curves all wait for the owner"),
        ({"body": report("toys", "ship / fix-first / needs-more-discovery")}, NIGHT, "has no 'Recommendation"),
        ({"words": "you decide"}, NIGHT, "without the owner's quoted words handing"),
        ({}, MORNING, "section 'toys': the review in the owner's absence ended"),
        ({"body": report("curves")}, NIGHT, "does not name 'toys'"),
        ({"body": ""}, NIGHT, "does not exist"),
    ],
)
def test_a_review_in_the_owners_absence_that_cannot_stand_in_is_refused_and_named(tmp_path: Path, change: dict, now: datetime, says: str) -> None:
    text = OBJECTIVES + AGREED + "\n" + ABSENCE + absent(tmp_path, **{"what": "toys", **change}) + absent(tmp_path, "curves sketch")
    with pytest.raises(AgreementError, match=says):
        check_agreement(["toys", "curves"], agreement(tmp_path, text), now)


STANDARD = "## Standard\n\n| What | Page | Owner's words | Time (UTC) |\n|---|---|---|---|\n"


def test_the_standard_page_is_read_with_the_owners_words_and_refused_when_not_recorded(tmp_path: Path) -> None:
    path = tmp_path / "objectives.md"
    path.write_text(OBJECTIVES + AGREED + STANDARD + '| standard | pages/arfc.html | "a pretty good one" | 2026-12-10 18:56 |\n')
    assert standard_page(path) == (tmp_path / "pages/arfc.html", '"a pretty good one"')
    path.write_text("## Standard\n\n| standard | pages/arfc.html | \"good\" | 2026-12-10 18:56 |\n")  # a table without its header row is read too
    assert standard_page(path)[1] == '"good"'
    for text in (OBJECTIVES + AGREED, OBJECTIVES + STANDARD, OBJECTIVES + STANDARD + "| standard | pages/arfc.html | fine | 2026-12-10 18:56 |\n"):
        path.write_text(text)
        with pytest.raises(AgreementError, match="record the page the owner named as the standard, with their words"):
            standard_page(path)


ASKED = '"Imagine that it\'s tomorrow morning. You have the whole night."'
NIGHT_ROW = f"| objectives 3 | none | {ASKED} | 2026-12-10 18:55 | 2026-12-11 08:00 |\n"


def test_a_section_is_held_only_by_the_objectives_it_serves_and_the_old_key_names_its_remedy(tmp_path: Path) -> None:
    later = OBJECTIVES.replace("| not shown: no stored runs |", "| later |")
    text = later + AGREED + '| toys | "good" | 2026-12-02 12:10 |\n| later sketch | "y" | 2026-12-02 12:11 |\n'
    check_agreement(["toys"], agreement(tmp_path, text))  # a part whose objectives are accepted is not held by the objectives of another part
    with pytest.raises(AgreementError, match="section 'later' serves objective 3, which the owner has not accepted"):
        check_agreement(["later"], agreement(tmp_path, text))
    old = text.replace("| objectives 1-2 |", "| objectives |")
    with pytest.raises(AgreementError, match="'objectives' in 'accepted by the owner' names no objective numbers: key the row as 'objectives <n>-<m>'"):
        check_agreement(["toys"], agreement(tmp_path, old))
    with pytest.raises(AgreementError, match="'objectives 1-9' in 'accepted by the owner' names objective 4, 5, 6, 7, 8, 9, which the objectives table does not have"):
        check_agreement(["toys"], agreement(tmp_path, text.replace("objectives 1-2", "objectives 1-9")))


def test_objectives_drawn_in_the_owners_absence_are_printed_not_accepted_and_permit_drawing_only_until_the_row_ends(tmp_path: Path) -> None:
    later = OBJECTIVES.replace("| not shown: no stored runs |", "| later |")
    text = later + AGREED + '| later sketch | "y" | 2026-12-02 12:11 |\n\n' + ABSENCE + NIGHT_ROW
    loaded = agreement(tmp_path, text)
    check_agreement(["later"], loaded, NIGHT)
    assert loaded.not_accepted_lines() == ["objectives 3: NOT ACCEPTED by the owner"]
    assert agreement_table(["later"], loaded).splitlines()[0] == "objectives 3: NOT ACCEPTED by the owner"
    assert "objectives 3" not in loaded.accepted  # the objectives are never marked accepted
    accepted = later + AGREED + '| later sketch | "y" | 2026-12-02 12:11 |\n| objectives 3 | "y" | 2026-12-11 09:13 |\n\n' + ABSENCE + NIGHT_ROW
    assert agreement(tmp_path, accepted).not_accepted_lines() == []  # once the owner accepts the range, the banner stops calling it not accepted
    assert "NOT ACCEPTED" not in agreement_table(["later"], agreement(tmp_path, accepted))
    with pytest.raises(AgreementError, match="section 'later' serves objective 3, which the owner has not accepted"):
        check_agreement(["later"], loaded, MORNING)
    for row, says in [(NIGHT_ROW.replace(ASKED, "you decide"), "without the owner's quoted words handing"), (NIGHT_ROW.replace("objectives 3", "objectives"), "a row here accepts nothing")]:
        with pytest.raises(AgreementError, match=says):
            check_agreement(["later"], agreement(tmp_path, later + AGREED + '| later sketch | "y" | 2026-12-02 12:11 |\n\n' + ABSENCE + row), NIGHT)


def test_a_page_the_owner_judges_whole_is_drawn_at_once_and_accepts_nothing(tmp_path: Path) -> None:
    whole = '| whole page | "send me the whole page" | 2026-12-20 11:40 |\n'
    with pytest.raises(AgreementError, match="all wait for the owner"):
        check_agreement(["toys", "curves"], agreement(tmp_path, OBJECTIVES + UNSKETCHED))
    agreed = agreement(tmp_path, OBJECTIVES + UNSKETCHED + whole)
    check_agreement(["toys", "curves"], agreed)
    assert agreed.not_accepted_lines(["toys", "curves"]) == ["sections toys, curves: drawn for the owner to judge as one page, NOT ACCEPTED yet"]
    assert not {"toys", "curves"} & agreed.cleared(datetime.now(UTC))
    with pytest.raises(AgreementError, match="without the owner's quoted words"):
        check_agreement(["toys"], agreement(tmp_path, OBJECTIVES + AGREED + whole.replace('"', "")))
    with pytest.raises(AgreementError, match="the owner has not accepted: send the table"):  # the objectives are still theirs to accept
        check_agreement(["toys", "curves"], agreement(tmp_path, OBJECTIVES + HEAD + whole))


def test_the_quantities_are_read_without_the_marks_of_the_table_and_each_says_how_it_is_computed(tmp_path: Path) -> None:
    """A word in bold or quotes never matched the page, so the check passed it in silence (review of 23 Dec 2026)."""
    path, head = tmp_path / "agreement.md", "## Quantities\n\n| Quantity | Symbol | How it is computed | Never called |\n|---|---|---|---|\n"
    path.write_text(head + '| **hedge ratio** | h | least squares | `amount`; "right share", **weight** |\n| spread | g | Y - hX | none. |\n| yield | y | from the price |\n| price | P | quoted | - |\n')
    assert quantity_names(path) == {"hedge ratio": ("amount", "right share", "weight"), "spread": (), "yield": (), "price": ()}
    for text, says in ((head, "are not listed"), (head + "| spread | g | | gap |\n", "does not say how it is computed")):
        path.write_text(text)
        with pytest.raises(AgreementError, match=says):
            quantity_names(path)
