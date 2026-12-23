"""Tests for explainer_glance: a page's builder refuses it until each section's first picture has passed a reader of the owner's description.

Run: python3 -m pytest scripts/test_explainer_glance.py -q   (from the skill folder; the browser test takes a few seconds)
The tests of the record need the figure check (`figure_read.py`) installed, the picture test a Chromium; each is skipped without.
"""

import shutil
import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))
import explainer_glance as glance  # noqa: E402
import explainer_publish  # noqa: E402
from explainer_agreement import AgreementError  # noqa: E402
from explainer_defined import DefinedError  # noqa: E402

TOOL = glance.reading_tool()
needs_tool = pytest.mark.skipif(TOOL is None, reason="figure_read.py is not installed")
needs_browser = pytest.mark.skipif(not any(Path.home().glob(glance.github_page.PLAYWRIGHT_BROWSERS)), reason="no browser to draw with")
READER = "someone who knows algebra and has never seen a neural network"
AGREEMENT = (
    '## Reader\n\n| What | Owner\'s words | Time (UTC) |\n|---|---|---|\n| reader | "{reader}" | 2026-12-22 00:01 |\n\n'
    "## Messages\n\n| Section | Message |\n|---|---|\n| a | A is small |\n| b | B is large |\n\n"
    "## Quantities\n\n| Quantity | Symbol | How it is computed | Never called |\n|---|---|---|---|\n| error | e | y - f | wobble |\n"
)


def section(name: str, lead: str = "lead", step: str = "step", equation: str = "e", colour: str = "teal", takeaway: str = "kept") -> str:
    """One folded section: its lead, its equation, a picture, a step nobody sees at first glance, and its takeaway."""
    return (
        f'<section class="fold"><h2 id="{name}">1. What is {name}?</h2><div class="inside"><p data-slot="lead">{lead}</p>'
        f'<div><math display="block"><mi>{equation}</mi></math></div><table><tr><td>4</td></tr></table><div class="figure"><svg width="90" height="60"><rect width="90" height="60" fill="{colour}"/></svg></div><p data-slot="step">{step}</p><p data-slot="takeaway">{takeaway}</p></div></section>'
    )


@pytest.fixture
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A draft of sections a and b with its agreement, the figure check's records in the test's own folder, and pictures that are each section's opening words."""
    (tmp_path / "index.html").write_text(section("a") + section("b"))
    (tmp_path / "agreement.md").write_text(AGREEMENT.format(reader=READER))
    if TOOL is not None:
        live = TOOL.SETTINGS_FILE.read_text()
        line = next(row for row in live.splitlines() if row.startswith("records = "))
        (tmp_path / "s.toml").write_text(live.replace(line, f'records = "{tmp_path / "records"}"'))
        monkeypatch.setenv("FIGURE_READ_SETTINGS", str(tmp_path / "s.toml"))

    def words(page: Path, pictures: dict[str, Path], _width: int) -> None:
        for name, out in pictures.items():
            out.parent.mkdir(exist_ok=True)
            out.write_text(page.read_text().split(f'id="{name}"')[1].split('<p data-slot="step">')[0])

    monkeypatch.setattr(glance, "take", words)
    return tmp_path


def build(desk: Path) -> None:
    """The builder's last step, with both sections still to read."""
    glance.check_glance(desk / "index.html", ["a", "b"], {"a": "a", "b": "b"}, desk / "agreement.md")


def read(picture: Path, same: str = "yes") -> None:
    """One reader's pass of a picture."""
    said = [w for q in TOOL.settings()["questions"] for w in ("--say", f"{q}=x")]
    for step in (["answer", picture, "--of", TOOL.digest(picture)[:TOOL.DIGEST_SHOWN], *said], ["verdict", picture, "--same", same]):
        subprocess.run([sys.executable, str(TOOL.TOOL), step[0], *map(str, step[1:])], check=True, capture_output=True)


@needs_tool
def test_the_build_is_refused_until_each_section_passes_and_again_when_one_changes(desk: Path, capsys: pytest.CaptureFixture[str]) -> None:
    a, b = (desk / "index_glance" / f"{n}.png" for n in "ab")
    with pytest.raises(glance.GlanceError, match=r"2 of the 2 sections .*\(a, b\)"):
        build(desk)
    read(a)
    read(b, same="no")
    with pytest.raises(glance.GlanceError, match=r"1 of the 2 sections .*\(b\)"):
        build(desk)
    (desk / "index.html").write_text(section("a", step="another step") + section("b", lead="a better lead"))
    with pytest.raises(glance.GlanceError, match=r"\(b\)"):  # what changed below a's opening asks for no read
        build(desk)
    read(b, same="no")
    build(desk)  # b's two reads are used: the page goes out with what is open on it, and says so
    assert "1 of 2 sections passed, 1 go to the owner only with their open questions" in capsys.readouterr().out


@needs_tool
def test_a_build_beside_the_same_page_elsewhere_takes_its_own_pictures(desk: Path) -> None:
    """A page tried out in another folder first left the draft's old pictures in place, and a reader judged those (23 Dec 2026)."""
    page, other = desk / "index.html", desk / "other" / "index.html"
    with pytest.raises(glance.GlanceError):
        build(desk)
    other.parent.mkdir()
    other.write_text(section("a", lead="new") + section("b"))
    with pytest.raises(glance.GlanceError):
        glance.check_glance(other, ["a", "b"], {"a": "a", "b": "b"}, desk / "agreement.md")
    page.write_text(other.read_text())
    with pytest.raises(glance.GlanceError):
        build(desk)
    assert "new" in (desk / "index_glance" / "a.png").read_text()


def test_the_build_holds_the_page_to_its_equations_and_names_before_any_picture_is_taken(desk: Path) -> None:
    page = desk / "index.html"
    page.write_text(section("a", lead="the wobble") + section("b"))
    with pytest.raises(DefinedError, match="a: it says 'wobble' for the error"):
        build(desk)
    assert not (desk / "index_glance").exists()
    if TOOL is None:  # what follows asks the figure check for its reads
        return
    accepted = '## Accepted by the owner\n\n| What | W | T |\n|---|---|---|\n| a | "good" | t |\n| b | "good" | t |\n'
    (desk / "agreement.md").write_text(AGREEMENT.format(reader=READER).split("## Quantities")[0] + accepted)
    with pytest.raises(glance.GlanceError, match="2 of the 2"):  # a page the owner has accepted is not held to it, also by a builder that has every section read
        build(desk)


@needs_tool
def test_the_reader_is_the_owners_to_describe_and_another_readers_pass_is_none(desk: Path) -> None:
    agreement = desk / "agreement.md"
    with pytest.raises(glance.GlanceError):
        build(desk)
    page = desk / "index.html"
    brief: Callable[[], str] = lambda: subprocess.run([sys.executable, str(TOOL.TOOL), "brief", str(page)], check=True, capture_output=True, text=True).stdout  # noqa: E731
    assert READER in brief()
    assert "general science" not in brief()
    for n in "ab":
        read(desk / "index_glance" / f"{n}.png")
    build(desk)
    agreement.write_text(AGREEMENT.format(reader="someone who has never seen a graph"))
    with pytest.raises(glance.GlanceError, match="2 of the 2"):
        build(desk)
    agreement.write_text(AGREEMENT.split("## Messages")[1])
    with pytest.raises(AgreementError, match="has no message"):
        build(desk)
    agreement.write_text("## Messages" + AGREEMENT.split("## Messages")[1])
    with pytest.raises(AgreementError, match="who reads the page"):
        build(desk)


@needs_tool
def test_publishing_needs_the_passes_and_the_served_page_keeps_them(desk: Path) -> None:
    """The report needs no glance line then, and the page the owner views is the draft without its banner."""
    draft, served, report, agreement = desk / "draft", desk / "served", desk / "report.md", desk / "agreement.md"
    draft.mkdir()
    page = draft / "index.html"
    page.write_text(explainer_publish.draft_banner() + "".join(section(n) for n in "ab"))
    (desk / "adj.md").write_text("Sections a and b\nRecommendation: ship\n")
    (desk / "standard.html").write_text('<h2 id="s">S</h2><p>a long enough paragraph of the standard page</p><table><tr><td>4</td></tr></table>')
    absent = "".join(f'| {n} | adj.md | "review it" | 2026-12-10 18:55 | 2026-12-11 07:00 |\n' for n in "ab")
    agreement.write_text(
        AGREEMENT.format(reader=READER) + "\n## Reviewed in the owner's absence\n\n| What | A | W | S | U |\n|---|---|---|---|---|\n" + absent
        + '\n## Standard\n\n| What | Page | W | T |\n|---|---|---|---|\n| standard | standard.html | "good" | t |\n'
    )
    (desk / "x_fix_list.md").write_text("none\n")
    report.write_text(f"page: {explainer_publish.fingerprint(draft)}\n" + "".join(f"read {n}: x\nanswer {n} 1: x\n" for n in "ab") + "no points\n")
    go = lambda: explainer_publish.publish(draft, served, report, agreement, datetime(2026, 12, 10, 22, 0, tzinfo=UTC))  # noqa: E731
    with pytest.raises(explainer_publish.PublishError, match="nobody has taken the first-glance pictures"):
        go()
    with pytest.raises(glance.GlanceError):
        glance.check_glance(page, ["a", "b"], {"a": "a", "b": "b"}, agreement)
    with pytest.raises(explainer_publish.PublishError, match="2 of the 2 sections"):
        go()
    for n in "ab":
        read(draft / "index_glance" / f"{n}.png")
    go()
    assert not (served / "index_glance").exists()
    assert TOOL.page_refusal((served / "index.html").resolve(), "", TOOL.settings()) is None
    shutil.rmtree(desk / "records" / "pages")  # built again with nothing left to read: no pictures, no report, and the owner may still be told of it
    report.unlink()
    go()
    assert TOOL.page_refusal((served / "index.html").resolve(), "", TOOL.settings()) is None


def test_a_page_with_sections_is_read_by_section(desk: Path) -> None:
    """A section without an id passed unread, and one read of the first screen cleared a whole page (review of 22 Dec 2026)."""
    run = lambda *a: subprocess.run([sys.executable, glance.__file__, str(desk / "index.html"), *a], capture_output=True, text=True, check=False)  # noqa: E731
    first_screen = run("--message", "one point", "--reader", READER)
    assert first_screen.returncode == 1
    assert "2 sections" in first_screen.stderr
    (desk / "index.html").write_text("<h2>No id</h2>" + section("b"))
    no_id = run("--agreement", str(desk / "agreement.md"))
    assert no_id.returncode == 1
    assert "has no id" in no_id.stderr


@needs_browser
def test_a_picture_holds_what_a_reader_meets_first_and_nothing_else(tmp_path: Path) -> None:
    page = tmp_path / "p.html"

    def pictures(html: str, ids: tuple[str, ...] = ("a", "b", "")) -> dict[str, bytes]:
        page.write_text(html)
        files = {i: tmp_path / f"{i or 'screen'}.png" for i in ids}
        glance.take(page, files)
        return {i: f.read_bytes() for i, f in files.items()}

    first = pictures(section("a") + section("b"))
    second = pictures(section("a", step="another step, far below").replace(">1. ", ">12. ") + section("b", equation="another equation"))
    assert first["a"] == second["a"]
    assert first["b"] != second["b"]
    assert first[""] != second[""]
    assert len({first["a"], first["b"], first[""]}) == 3  # noqa: PLR2004 - the three pictures
    other = pictures(section("a", colour="navy") + section("b", takeaway="another"), ("a", "b"))
    assert first["a"] != other["a"]
    assert first["b"] != other["b"]
    drawn = '<svg width="90" height="20"><rect width="90" height="20"/><text y="15">{}</text></svg>'
    bare = section("c").replace('<div class="figure">', '<div class="figure" hidden>').replace("<svg", "<i").replace("</svg", "</i")
    boxed = lambda colour: section("d", lead=f"</p><ul><li><div>{drawn.format('')}</div></li></ul><p>", colour=colour)  # noqa: E731
    plain = pictures(section("a", lead=drawn.format("")) + section("b", lead=drawn.format("axis")) + bare + boxed("teal"), ("a", "b", "c", "d"))
    changed = pictures(section("a", lead=drawn.format(""), colour="navy") + section("b", lead=drawn.format("axis"), colour="navy") + bare.replace(">step<", ">another step<") + boxed("navy"), ("a", "b", "c", "d"))
    assert plain["a"] != changed["a"]  # an icon in the lead is not the first figure
    assert plain["b"] == changed["b"]  # a chart in the lead is
    assert plain["d"] == changed["d"]  # and so is a drawing in a box of its own
    assert plain["c"] == changed["c"]  # where nothing is drawn, the table is
