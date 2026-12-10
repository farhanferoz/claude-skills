"""Tests for explainer_publish: a page reaches the owner's folder only with a clear report on that very page.

Run: python3 -m pytest scripts/test_explainer_publish.py -q   (from the skill folder; under a second)
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))
from explainer_publish import PublishError, check_draft, fingerprint, publish  # noqa: E402


def page(text: str) -> str:
    """A rendered page of one section whose prose is `text`: a slotted block, within the standard's longest paragraph."""
    return f'<h2>S</h2><p data-slot="lead">{text}</p>'


@pytest.fixture
def folders(tmp_path: Path) -> tuple[Path, Path, Path]:
    draft, served = tmp_path / "draft", tmp_path / "served"
    (draft / "tables").mkdir(parents=True)
    served.mkdir()
    (tmp_path / "standard.html").write_text(page("a longer paragraph of the standard page, with room for the drafts below"))
    (draft / "standard.txt").write_text(f"{tmp_path / 'standard.html'}\n")
    (draft / "index.html").write_text(page("new"))
    (served / "index.html").write_text("old")
    (served / "page_plan.md").write_text("kept")
    return draft, served, tmp_path / "report.md"


@pytest.mark.parametrize(
    ("points", "says"),
    [
        ("- [open] the dashed curve is not explained", "open: the dashed curve"),
        ("- [minor] legend colour", "unknown state"),
        ("- [owner] long caption", "not quoted"),
        ("- [small] legend colour", "no fix is named"),
        ("", "does not say 'no points'"),
    ],
)
def test_a_report_with_anything_left_is_refused(folders: tuple[Path, Path, Path], points: str, says: str) -> None:
    draft, served, report = folders
    report.write_text(f"page: {fingerprint(draft)}\n{points}\n")
    with pytest.raises(PublishError, match=says):
        publish(draft, served, report)
    assert (served / "index.html").read_text() == "old"


def test_a_clear_report_publishes_that_page_and_no_later_one(folders: tuple[Path, Path, Path]) -> None:
    draft, served, report = folders
    with pytest.raises(PublishError, match="does not name this page"):
        publish(draft, served, report)
    report.write_text(f'page: {fingerprint(draft)}\n- [fixed] s undefined\n- [owner] long: "fine"\n')
    publish(draft, served, report)
    assert (served / "index.html").read_text() == page("new")
    assert (served / "page_plan.md").read_text() == "kept"
    with pytest.raises(PublishError, match="folder the owner views"):
        check_draft(served)
    check_draft(draft)
    (draft / "index.html").write_text(page("changed after the read"))
    with pytest.raises(PublishError, match="does not name this page"):
        publish(draft, served, report)


def test_a_small_fix_after_the_read_needs_no_second_read_but_an_open_point_does(folders: tuple[Path, Path, Path]) -> None:
    draft, served, report = folders
    read = f"page: {fingerprint(draft)}\n"
    (draft / "index.html").write_text(page("small fix"))
    now = f"fixed as: {fingerprint(draft)}\n"
    for text, says in [(read + now, "does not name this page"), (read + now + "- [small] pale => darkened\n- [open] lost", "open: lost"), (now + "- [small] pale => darkened\n", "does not name")]:
        report.write_text(text)
        with pytest.raises(PublishError, match=says):
            publish(draft, served, report)
    report.write_text(read + now + "- [small] pale => darkened\n")
    publish(draft, served, report)
    assert (served / "index.html").read_text() == page("small fix")


def test_a_draft_without_a_named_standard_or_with_a_page_denser_than_it_is_not_published(folders: tuple[Path, Path, Path]) -> None:
    draft, served, report = folders
    report.write_text(f"page: {fingerprint(draft)}\nno points\n")
    (draft / "standard.txt").unlink()
    with pytest.raises(PublishError, match="standard.txt is missing"):
        publish(draft, served, report)
    (draft / "standard.txt").write_text(str(report.parent / "standard.html"))
    (draft / "index.html").write_text(page("word " * 80))
    report.write_text(f"page: {fingerprint(draft)}\nno points\n")
    with pytest.raises(PublishError, match="the standard's longest paragraph"):
        publish(draft, served, report)
    assert (served / "index.html").read_text() == "old"
