"""Tests for explainer_publish: a page reaches the owner's folder only with a clear report on that very page.

Run: python3 -m pytest scripts/test_explainer_publish.py -q   (from the skill folder; under a second)
"""

import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))
import explainer_glance  # noqa: E402
from explainer_budget import BANNER_ID  # noqa: E402
from explainer_publish import PublishError, check_draft, draft_banner, fingerprint, publish, sections_to_read  # noqa: E402

NOW = datetime(2026, 12, 10, 22, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _no_figure_check(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests are of the report alone; test_explainer_glance has the page's first-glance record."""
    monkeypatch.setattr(explainer_glance, "TOOL_DIRS", ())


BODY = '<h2 id="s">S</h2><p data-slot="lead">{}</p>'


def page(text: str) -> str:
    """A draft of one section `s` whose prose is `text`: a slotted block within the standard's longest paragraph, under the draft banner."""
    return draft_banner(["objectives 3-4: NOT ACCEPTED by the owner"]) + BODY.format(text)


def served_page(text: str) -> str:
    """The same page as the owner sees it: no banner."""
    return BODY.format(text)


STANDARD_ROW = '| standard | standard.html | "a pretty good one" | 2026-12-10 18:56 |\n'
STANDARD_HEAD = "## Standard\n\n| What | Page | Owner's words | Time (UTC) |\n|---|---|---|---|\n"
ACCEPTED_BY_OWNER = '## Accepted by the owner\n\n| What | Owner\'s words | Time (UTC) |\n|---|---|---|\n| s | "good" | 2026-12-10 12:00 |\n\n'
ABSENCE_HEAD = "## Reviewed in the owner's absence\n\n| What | Adjudication | Owner's words handing over the review | Said (UTC) | Until (UTC) |\n|---|---|---|---|---|\n"
ADJUDICATED = '| s | adj.md | "also adjudicate the demo. Individual parts as well." | 2026-12-10 18:55 | 2026-12-11 07:00 |\n'
CLEARED = ABSENCE_HEAD + ADJUDICATED + "\n"  # section `s` is cleared by a review, not by the owner, so a reader is needed


@pytest.fixture
def agreement(tmp_path: Path) -> Path:
    """An agreement file whose Standard row names standard.html beside it, whose section `s` a review in the owner's absence cleared, and a fix list with items 1 and 2."""
    path = tmp_path / "agreement.md"
    (tmp_path / "adj.md").write_text("Adjudication of section s\nRecommendation: ship\n")
    path.write_text(CLEARED + STANDARD_HEAD + STANDARD_ROW)
    (tmp_path / "page_fix_list.md").write_text("| # | Time | Words |\n|---|---|---|\n| 1 | t | \"a\" |\n| 2 | t | \"b\" |\n")
    return path


@pytest.fixture
def folders(tmp_path: Path) -> tuple[Path, Path, Path]:
    draft, served = tmp_path / "draft", tmp_path / "served"
    (draft / "tables").mkdir(parents=True)
    served.mkdir()
    (tmp_path / "standard.html").write_text(served_page("a longer paragraph of the standard page, with room for the drafts below"))
    (draft / "index.html").write_text(page("new"))
    (served / "index.html").write_text("old")
    (served / "page_plan.md").write_text("kept")
    return draft, served, tmp_path / "report.md"


def read(draft: Path, extra: str = "no points\n", fixes: str = "fix 1: yes, s\nfix 2: yes, s\n") -> str:
    """A reader's report on the draft: its section's read, glance and answer lines, the fix lines, then `extra`."""
    return f'page: {fingerprint(draft)}\nread s: wide.png\nglance s: "the step"\nanswer s 1: a\n{fixes}{extra}'


def test_a_report_with_anything_left_is_refused(folders: tuple[Path, Path, Path], agreement: Path) -> None:
    draft, served, report = folders
    for points, says in [
        ("- [open] the dashed curve is not explained", "open: the dashed curve"),
        ("- [minor] legend colour", "unknown state"),
        ("- [owner] long caption", "not quoted"),
        ("- [small] legend colour", "no fix is named"),
        ("", "does not say 'no points'"),
    ]:
        report.write_text(read(draft, points))
        with pytest.raises(PublishError, match=says):
            publish(draft, served, report, agreement, NOW)
    assert (served / "index.html").read_text() == "old"


def test_a_clear_report_publishes_that_page_without_its_banner_and_no_later_one(folders: tuple[Path, Path, Path], agreement: Path) -> None:
    draft, served, report = folders
    with pytest.raises(PublishError, match="does not name this page"):
        publish(draft, served, report, agreement, NOW)
    report.write_text(read(draft, '- [fixed] s undefined\n- [owner] long: "fine"\n'))
    publish(draft, served, report, agreement, NOW)
    assert (served / "index.html").read_text() == served_page("new")
    assert BANNER_ID not in (served / "index.html").read_text()
    assert BANNER_ID in (draft / "index.html").read_text()
    assert (served / "page_plan.md").read_text() == "kept"
    with pytest.raises(PublishError, match="folder the owner views"):
        check_draft(served)
    check_draft(draft)
    (draft / "index.html").write_text(page("changed after the read"))
    with pytest.raises(PublishError, match="does not name this page"):
        publish(draft, served, report, agreement, NOW)


def test_a_small_fix_after_the_read_needs_no_second_read_but_an_open_point_does(folders: tuple[Path, Path, Path], agreement: Path) -> None:
    draft, served, report = folders
    first = read(draft)
    (draft / "index.html").write_text(page("small fix"))
    now = f"fixed as: {fingerprint(draft)}\n"
    for text, says in [(first + now, "does not name this page"), (first + now + "- [small] pale => darkened\n- [open] lost", "open: lost"), (now + "- [small] pale => darkened\n", "does not name")]:
        report.write_text(text)
        with pytest.raises(PublishError, match=says):
            publish(draft, served, report, agreement, NOW)
    report.write_text(first + now + "- [small] pale => darkened\n")
    publish(draft, served, report, agreement, NOW)
    assert (served / "index.html").read_text() == served_page("small fix")


def test_a_draft_is_not_published_when_the_agreement_names_no_standard_or_the_page_is_denser_than_it(folders: tuple[Path, Path, Path], agreement: Path) -> None:
    draft, served, report = folders
    report.write_text(read(draft))
    agreement.write_text(CLEARED + STANDARD_HEAD)  # the owner named no standard
    with pytest.raises(PublishError, match="record the page the owner named as the standard"):
        publish(draft, served, report, agreement, NOW)
    agreement.write_text(CLEARED + STANDARD_HEAD + STANDARD_ROW)
    (draft / "index.html").write_text(page("word " * 80))
    report.write_text(read(draft))
    with pytest.raises(PublishError, match="the standard's longest paragraph"):
        publish(draft, served, report, agreement, NOW)
    assert (served / "index.html").read_text() == "old"


@pytest.mark.parametrize(
    ("old", "new", "says"),
    [
        ("read s: wide.png\n", "", "no `read s` line"),
        ("glance s:", "glanced s:", "no `glance s` line"),
        ("answer s 1:", "answer t 1:", "no `answer s` line"),
        ("fix 2: yes, s\n", "", "fix 2: the report has no `fix 2"),
        ("fix 2: yes", "fix 2: Partly", "fix 2: answered 'partly'"),
        ("fix 2: yes", "fix 2: NO", "fix 2: answered 'no'"),
        ("fix 2: yes, s", "fix 2: outside S, s", "'outside' must name a section that carries it and that is not in this draft"),
    ],
)
def test_a_report_without_a_line_for_every_section_and_fix_item_or_answering_no_or_partly_is_refused(
    folders: tuple[Path, Path, Path], agreement: Path, old: str, new: str, says: str
) -> None:
    draft, served, report = folders
    report.write_text(read(draft).replace(old, new))
    with pytest.raises(PublishError, match=says):
        publish(draft, served, report, agreement, NOW)
    report.write_text(read(draft, fixes="FIX 1: Yes, s\nfix 2: outside p3-next, the whole page\n"))  # case is ignored; a section outside the draft may carry an item
    publish(draft, served, report, agreement, NOW)


def test_a_draft_without_its_banner_or_a_fix_list_is_refused(folders: tuple[Path, Path, Path], agreement: Path) -> None:
    draft, served, report = folders
    (draft / "index.html").write_text(served_page("new"))
    report.write_text(read(draft))
    with pytest.raises(PublishError, match="exactly one banner element, written by draft_banner"):
        publish(draft, served, report, agreement, NOW)
    (draft / "index.html").write_text(draft_banner() + page("new"))  # two banners
    report.write_text(read(draft))
    with pytest.raises(PublishError, match="exactly one banner"):
        publish(draft, served, report, agreement, NOW)
    (draft / "index.html").write_text(page("new"))
    report.write_text(read(draft))
    (agreement.parent / "page_fix_list.md").unlink()
    with pytest.raises(PublishError, match="no fix list"):
        publish(draft, served, report, agreement, NOW)


def adjudication(tmp_path: Path, verdict: str) -> str:
    """The absence table's row for section `s`, with an adjudication report ending in `verdict`."""
    (tmp_path / "adj.md").write_text(f"Adjudication of section s\nRecommendation: {verdict}\n")
    return ADJUDICATED



def test_a_section_with_neither_the_owners_acceptance_nor_a_clearing_review_is_not_published(folders: tuple[Path, Path, Path], agreement: Path) -> None:
    draft, served, report = folders
    report.write_text(read(draft))
    tmp = agreement.parent
    for accepted, verdict, now, says in [
        (False, "fix-first", NOW, "section 's' has neither a row in 'Accepted by the owner' nor a section row"),  # fix-first clears nothing
        (False, "ship", datetime(2026, 12, 11, 9, 0, tzinfo=UTC), "section 's' has neither"),  # the review ended
    ]:
        agreement.write_text(STANDARD_HEAD + STANDARD_ROW + "\n" + ABSENCE_HEAD + adjudication(tmp, verdict))
        with pytest.raises(PublishError, match=says):
            publish(draft, served, report, agreement, now)
    agreement.write_text(STANDARD_HEAD + STANDARD_ROW + "\n" + ABSENCE_HEAD + adjudication(tmp, "ship"))
    publish(draft, served, report, agreement, NOW)  # a ship before the row's end clears it; the owner's acceptance is not needed
    (draft / "index.html").write_text(page("new").replace('<h2 id="s">', "<h2>"))
    report.write_text(read(draft))
    with pytest.raises(PublishError, match="a section .<h2>. has no id"):
        publish(draft, served, report, agreement, NOW)


def test_a_page_of_sections_that_do_not_fold_is_not_published(folders: tuple[Path, Path, Path], agreement: Path) -> None:
    draft, served, report = folders
    (draft / "index.html").write_text(page("new") + '<h2 id="t">T</h2><p data-slot="lead">more</p>')
    report.write_text(read(draft))
    with pytest.raises(PublishError, match="2 of 2 sections do not fold"):
        publish(draft, served, report, agreement, NOW)
    assert (served / "index.html").read_text() == "old"


def fold(name: str, number: int, text: str) -> str:
    """One folded section as the builder writes it, its number in the heading."""
    return f'<section class="fold"><h2 id="{name}">{number}. {name}?<span class="answer">a</span></h2><div class="inside"><p data-slot="lead">{text}</p></div></section>'


def test_only_new_or_changed_sections_need_a_reader(folders: tuple[Path, Path, Path], agreement: Path) -> None:
    """The owner, 20 Dec 2026, of a read of 14 sections of which 12 were approved: "a whole page, then this is very ridiculous wastage"."""
    _, served, _ = folders
    agreement.write_text(ACCEPTED_BY_OWNER + STANDARD_HEAD + STANDARD_ROW)
    both = fold("s", 1, "one") + fold("t", 2, "two")
    assert sections_to_read(both, served, agreement) == ["t"]  # never served: the owner accepted s, nobody read t
    (served / "index.html").write_text(both + "<script>old</script>")
    moved = fold("new", 1, "zero") + fold("s", 2, "one") + fold("t", 3, "two") + "<script>new</script>"
    assert sections_to_read(moved, served, agreement) == ["new"]  # a section in front, and the page's script, change no other section
    assert sections_to_read(both.replace("one", "ONE"), served, agreement) == ["s"]  # changed since served: read again, accepted or not


def test_an_unchanged_page_needs_no_report_and_answered_fix_items_stay_answered(folders: tuple[Path, Path, Path], agreement: Path) -> None:
    draft, served, report = folders
    report.write_text(read(draft))
    publish(draft, served, report, agreement, NOW)
    publish(draft, served, report.with_name("none.md"), agreement, NOW)  # nothing new: no report is asked for
    (draft / "index.html").write_text(page("changed"))
    second = report.with_name("second.md")
    second.write_text(read(draft, fixes=""))  # items 1 and 2 were answered in the first report
    publish(draft, served, second, agreement, NOW)
    (agreement.parent / "page_fix_list.md").write_text("| 1 | t | a |\n| 2 | t | b |\n| 3 | t | c |\n")
    (draft / "index.html").write_text(page("changed again"))
    second.write_text(read(draft, fixes=""))
    with pytest.raises(PublishError, match="sections to read: s, no others") as refused:
        publish(draft, served, second, agreement, NOW)
    assert "fix 3" in str(refused.value)
    assert "fix 1" not in str(refused.value)


def test_the_script_loads_from_an_installed_cache(tmp_path: Path) -> None:
    plugins = Path(__file__).resolve().parents[4]
    for name in ("research-method", "guards", "research-report"):
        shutil.copytree(plugins / name, tmp_path / name / "1.0.0")
    assets = tmp_path / "research-method/1.0.0/skills/explainer-page/assets"
    code = "import explainer_budget, explainer_publish; assert explainer_budget.DENSITY_LUA.is_file()"
    done = subprocess.run([sys.executable, "-c", code], cwd=assets, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
