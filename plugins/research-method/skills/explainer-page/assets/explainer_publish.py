"""Publishing an explainer page: the folder the owner views changes only by `publish`, after an independent read.

Cold reads were a written rule, and four of five versions of the two-stage page (2 Dec 2026) reached the owner without
one. A reader's report names the page it read by fingerprint and lists every point, one line each:

    page: 3f2a9c...
    - [open] the dashed curve is not explained
    - [small] the legend swatch is too pale => darkened it
    - [fixed] the symbol s is undefined
    - [owner] the caption is long: "fine as it is"

or the line `no points`. An [open] point needs another read. A [small] one (the reader's word) needs only its fix, after
`=>`; the author then adds `fixed as: <fingerprint>`, the version after those fixes. The check cannot tell whether a
report is honest or a fix is small, so `publish` prints both.

    python explainer_publish.py DRAFT_DIR SERVED_DIR REPORT AGREEMENT
    python explainer_publish.py --to-read DRAFT_DIR SERVED_DIR AGREEMENT

Only new content is read (20 Dec 2026, the owner, of a third read of a page whose first 12 of 14 sections they had approved: "this is
very ridiculous wastage"). A section needs no reader while it is word for word the served one, or when the owner has accepted it and it
was never served; `--to-read` prints the sections left, which is all a reader is sent. The report answers for those sections
alone, and for the fix list's items that the report of the served version has not already answered yes or outside. With no section left,
no report is asked for. `publish` prints the sections it let through unread: a section changed after the owner accepted it and before
it was first served is in that list, so look at it.

Besides the points, the report carries, for every `<h2 id>` to be read, a `read <id>:` line, an `answer <id> <n>:` line and, only where the
figure check is not installed, a `glance <id>:` line (the section's step of the story, written from its opening-view crop alone): where it is,
`explainer_glance` has had each section read at first glance, and `publish` refuses a page with one left. It also carries one
`fix <n>: yes|no|outside <section>, <place>` line for every item of the fix list beside the agreement file. A `no`, a
`partly`, a missing line or an `outside` naming a section of this draft is refused (10 Dec 2026).

A draft carries one banner element (`draft_banner`), which `publish` strips from the served copy, and every section of it
has the owner's acceptance or a clearing review in their absence in the agreement file.

The written page is checked again here (10 Dec 2026): `publish` reads the page the owner named as the standard from the
agreement file (`explainer_agreement.standard_page`, never from a file the builder writes) and refuses when the agreement
names none or the draft's index.html breaks `explainer_budget.check_written` against it. A page of several sections is refused unless each
one folds to its heading (`explainer_fold`, 20 Dec 2026).
"""

from __future__ import annotations

import hashlib
import html
import re
import shutil
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path

from explainer_agreement import Agreement, AgreementError, standard_page
from explainer_budget import BANNER_ID, BudgetError, Standard, check_written
from explainer_fold import fold_problem
from explainer_glance import crops_folder, reading_tool
from sibling_plugin import sibling_plugin

# The reader's report is shared with results-note; it lives in the guards plugin.
READER_REPORT_DIR = sibling_plugin("guards", "hooks/lib")
sys.path.insert(0, str(READER_REPORT_DIR))
try:
    from reader_report import point_problems, points
except ImportError as missing:
    msg = f"reader_report.py not found in {READER_REPORT_DIR}: install the guards plugin from the same marketplace"
    raise SystemExit(msg) from missing

#: The file that marks a folder as the one the owner views (a format fact).
MARKER = ".published"
#: A reader's answer to one fix-list item: `fix <n>: yes|no|partly|outside <section>, <place>` (a format fact).
_FIX = re.compile(r"^fix (\d+): *(\w+)[ \t]*([^,\n]*)", re.M | re.I)
#: A fix list's items are its table rows that start with the item's number (a format fact).
_FIX_ITEM = re.compile(r"^\|\s*(\d+)\s*\|", re.M)
#: The first line of a draft's banner (a format fact: the words are the rule's, the owner's lines follow it).
DRAFT_BANNER = "Draft, not cleared by a reader"
#: The banner as `draft_banner` writes it: one paragraph of text and line breaks, so it can be found and cut out whole (a format fact).
_BANNER = re.compile(rf'<p id="{BANNER_ID}"[^>]*>(?:[^<]|<br\s*/?>)*</p>\s*')


class PublishError(ValueError):
    """The page may not reach the owner as it stands."""


def fingerprint(folder: Path) -> str:
    """The page's identity: the hash of its index.html."""
    return hashlib.sha256((folder / "index.html").read_bytes()).hexdigest()[:16]


def check_draft(out: Path) -> None:
    """Refuse to build straight into a folder the owner views."""
    if (out / MARKER).exists():
        raise PublishError(f"{out} is the folder the owner views: build into a draft folder, have it read, then publish it")


def draft_banner(not_accepted: Sequence[str] = ()) -> str:
    """The draft's one banner element: "Draft, not cleared by a reader", then each line of `not_accepted` (the agreement's NOT ACCEPTED lines)."""
    return f'<p id="{BANNER_ID}">' + "<br>".join(html.escape(line) for line in (DRAFT_BANNER, *not_accepted)) + "</p>"


def banner_problem(page_html: str) -> str | None:
    """Why the draft's banner is wrong: it must carry exactly one, written by `draft_banner`; None when it does."""
    if len(_BANNER.findall(page_html)) == 1 and page_html.count(f'id="{BANNER_ID}"') == 1:
        return None
    return f"the page must carry exactly one banner element, written by draft_banner() (id {BANNER_ID}), so a draft is never read as cleared"


class _SectionIds(HTMLParser):
    """The `id` of every <h2> of a page, None where it has none."""

    def __init__(self) -> None:
        super().__init__()
        self.ids: list[str | None] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "h2":
            self.ids.append(dict(attrs).get("id"))


def section_ids(page_html: str) -> list[str | None]:
    """The `id` of each <h2> section of the page, None for one without."""
    reader = _SectionIds()
    reader.feed(page_html)
    return reader.ids


#: A section's number before its question: it moves when a section is added in front, which changes nothing to read (a format fact).
_NUMBER = re.compile(r"(<h2\b[^>]*>)\s*\d+\.\s*")


def section_bodies(page_html: str) -> dict[str, str]:
    """Each named section's HTML, from its `<h2 id>` to the end of its fold or the next `<h2>`, without its number."""
    parts = [p.split("</section>", 1)[0] for p in re.split(r"(?=<h2\b)", page_html)[1:]]  # the last one ends before the page's own scripts
    return {i: _NUMBER.sub(r"\1", part) for part in parts if (i := section_ids(part)[0])}


def sections_to_read(page_html: str, served: Path | None, agreement: Path) -> list[str]:
    """The draft's sections that need a reader: changed since they were served, or never served and not accepted by the owner."""
    old = served / "index.html" if served else None
    before = section_bodies(old.read_text()) if old and old.exists() else {}
    accepted = Agreement.load(agreement).accepted
    return [i for i, body in section_bodies(page_html).items() if (before[i] != body if i in before else i.lower() not in accepted)]


def answered_before(served: Path) -> set[str]:
    """The fix-list items that a report of a served version (the marker's lines, one a publish) answered yes or outside."""
    marker = served / MARKER
    lines = marker.read_text().splitlines() if marker.exists() else []
    reports = [Path(line.split(" ", 1)[1]) for line in lines if " " in line]
    return {n for r in reports if r.is_file() for n, state, _ in _FIX.findall(r.read_text()) if state.lower() in {"yes", "outside"}}


def fix_numbers(agreement: Path) -> list[str]:
    """The item numbers of the fix list beside the agreement file (`*fix_list.md`); refuses when there is no such file."""
    lists = sorted(agreement.parent.glob("*fix_list.md"))
    if not lists:
        msg = f"no fix list (*fix_list.md) beside {agreement}: open one (explainer-page step 0) so every item the owner raised can be checked"
        raise PublishError(msg)
    return sorted({n for f in lists for n in _FIX_ITEM.findall(f.read_text())}, key=int)


def _fix_problems(text: str, ids: Sequence[str], numbers: Sequence[str]) -> list[str]:
    answered = {n for n, _, _ in _FIX.findall(text)}
    out = [f"fix {n}: the report has no `fix {n}: yes|no|outside <section>, <place>` line" for n in numbers if n not in answered]
    for n, state, rest in _FIX.findall(text):
        state, where = state.lower(), rest.strip()
        if state in {"no", "partly"}:
            out.append(f"fix {n}: answered '{state}': make the page do it (an item about the whole page or how the text reads is never 'outside')")
        elif state == "outside" and (not where or where.lower() in {i.lower() for i in ids}):
            out.append(f"fix {n}: 'outside' must name a section that carries it and that is not in this draft ('{where}'): answer yes or no")
        elif state not in {"yes", "outside"}:
            out.append(f"fix {n}: unknown answer '{state}' (yes, no or outside <section>)")
    return out


def _section_lines_problems(text: str, ids: Sequence[str]) -> list[str]:
    """A `read` and an `answer` line for every section to read, and a `glance` line where no first-glance record is kept."""
    kinds = {"read": r"read {id}:", "answer": r"answer {id}\b"} | ({} if reading_tool() else {"glance": r"glance {id}:"})
    return [
        f"section '{i}': the report has no `{kind} {i}` line"
        for i in ids
        for kind, pattern in kinds.items()
        if not re.search("^" + pattern.format(id=re.escape(i)), text, re.M | re.I)
    ]


def report_problems(text: str, page: str, ids: Sequence[str] = (), numbers: Sequence[str] = (), drafted: Sequence[str] = ()) -> list[str]:
    """Why a reader's report does not clear the page with fingerprint `page`: `ids` are the sections to read, `numbers` the fix-list items to answer, `drafted` every section of the draft."""
    small = [p for s, p in points(text) if s == "small"]
    read = re.search(rf"^page: {page}$", text, re.M) or (small and re.search(rf"^fixed as: {page}$", text, re.M) and re.search(r"^page: \w+$", text, re.M))
    out = [] if read else [f"it does not name this page (page: {page}): have this version read"]
    return out + point_problems(text) + _section_lines_problems(text, ids) + _fix_problems(text, drafted or ids, numbers)


def written_problem(draft: Path, agreement: Path) -> str | None:
    """Why the draft's written page may not be published: the agreement names no standard, or the text breaks it; None when it holds."""
    try:
        page, _ = standard_page(agreement)
        check_written((draft / "index.html").read_text(), Standard.from_page(page))
    except (AgreementError, BudgetError) as e:
        return str(e)
    return None


def acceptance_problems(ids: Sequence[str | None], agreement: Path, now: datetime) -> list[str]:
    """Sections of the draft that the owner has not accepted and no review in their absence clears now, and sections with no id."""
    try:
        cleared = Agreement.load(agreement).cleared(now)
    except AgreementError as e:
        return [str(e)]
    out = [f"a section (<h2>) has no id: give it the id its agreement row names ({agreement})" for i in ids if not i]
    return out + [
        f"section '{i}' has neither a row in 'Accepted by the owner' nor a section row in 'Reviewed in the owner's absence' that clears it now "
        f"(an adjudication ending 'Recommendation: ship', before the row's end) in {agreement}"
        for i in ids
        if i and i.lower() not in cleared
    ]


def publish(draft: Path, served: Path, report: Path, agreement: Path, now: datetime | None = None) -> None:
    """Copy the read draft, without its banner, over the folder the owner views, once its written page holds the standard, every section is cleared and a reader's report clears it."""
    page_html = (draft / "index.html").read_text()
    if problem := banner_problem(page_html) or fold_problem(page_html) or written_problem(draft, agreement):
        raise PublishError(f"{draft} may not be published:\n  {problem}")
    ids = section_ids(page_html)
    if problems := acceptance_problems(ids, agreement, now or datetime.now(UTC)):
        raise PublishError(f"{draft} may not be published:\n  " + "\n  ".join(problems))
    unread = sections_to_read(page_html, served, agreement)
    numbers = fix_numbers(agreement)
    if carried := [i for i in ids if i and i not in unread]:
        print(f"not read again (unchanged since served, or accepted by the owner): {', '.join(carried)}")
    if unread:
        text = report.read_text() if report.exists() else ""
        before = answered_before(served)
        problems = report_problems(text, fingerprint(draft), unread, [n for n in numbers if n not in before], [i for i in ids if i])
        if (tool := reading_tool()) and (left := tool.page_refusal((draft / "index.html").resolve(), text, tool.settings())):
            problems.append(f"{left[1]}\n  (for publishing, the line goes into this report)")
        if problems:
            raise PublishError(f"{report} does not clear {draft} (sections to read: {', '.join(unread)}, no others):\n  " + "\n  ".join(problems))
        print(f"reader's report {report}:\n{text}")
    page = served / "index.html"
    shutil.copytree(draft, served, dirs_exist_ok=True, ignore=shutil.ignore_patterns(crops_folder(page).name))
    page.write_text(_BANNER.sub("", page_html))
    if tool := reading_tool():  # the same page without its banner; with nothing left to read it may have no pictures, and the owner may still be told of it
        drawn, conf = (draft / "index.html").resolve(), tool.settings()
        if tool.page_crops(drawn, conf) is None:
            tool.register_page(page.resolve(), {}, [], "", conf)
        else:
            tool.same_page(drawn, page.resolve(), conf)
    marker = served / MARKER
    earlier = marker.read_text() if marker.exists() else ""
    marker.write_text(f"{earlier}{fingerprint(draft)}{f' {report}' if unread else ''}\n")


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--to-read":  # noqa: PLR2004 - the flag, two folders and the agreement
        draft_dir, served_dir, agreed = (Path(a) for a in sys.argv[2:])
        left = sections_to_read((draft_dir / "index.html").read_text(), served_dir, agreed)
        print("\n".join(left) if left else "nothing to read: no reader is needed")
        raise SystemExit(0)
    if len(sys.argv) != 5:  # noqa: PLR2004 - the command's four arguments
        raise SystemExit(__doc__)
    publish(*(Path(a) for a in sys.argv[1:]))
