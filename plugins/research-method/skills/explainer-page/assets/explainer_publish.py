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

    python explainer_publish.py DRAFT_DIR SERVED_DIR REPORT

The written page is checked again here (10 Dec 2026): the builder writes `standard.txt` into the draft, one line, the path
of the page the owner named as the standard, and `publish` refuses a draft without it or whose index.html breaks
`explainer_budget.check_written` against that page.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import sys
from pathlib import Path

from explainer_budget import BudgetError, Standard, check_written

#: The file in a draft that names the standard page its written text is held to (a format fact).
STANDARD_FILE = "standard.txt"
#: The file that marks a folder as the one the owner views (a format fact).
MARKER = ".published"
_POINT = re.compile(r"^- \[(\w+)\] (.+)$", re.M)
STATES = {"open", "small", "fixed", "owner"}


class PublishError(ValueError):
    """The page may not reach the owner as it stands."""


def fingerprint(folder: Path) -> str:
    """The page's identity: the hash of its index.html."""
    return hashlib.sha256((folder / "index.html").read_bytes()).hexdigest()[:16]


def check_draft(out: Path) -> None:
    """Refuse to build straight into a folder the owner views."""
    if (out / MARKER).exists():
        raise PublishError(f"{out} is the folder the owner views: build into a draft folder, have it read, then publish it")


def report_problems(text: str, page: str) -> list[str]:
    """Why a reader's report does not clear the page with fingerprint `page`."""
    points = _POINT.findall(text)
    small = [p for s, p in points if s == "small"]
    read = re.search(rf"^page: {page}$", text, re.M) or (small and re.search(rf"^fixed as: {page}$", text, re.M) and re.search(r"^page: \w+$", text, re.M))
    out = [] if read else [f"it does not name this page (page: {page}): have this version read"]
    out += [f"no fix is named after '=>': {p}" for p in small if not re.search(r"=> *\S", p)]
    out += [] if points or re.search(r"^no points$", text, re.M) else ["it lists no points and does not say 'no points'"]
    out += [f"unknown state [{s}]: {p}" for s, p in points if s not in STATES]
    out += [f"open: {p}" for s, p in points if s == "open"]
    return out + [f"the owner's words are not quoted: {p}" for s, p in points if s == "owner" and not re.search(r'"[^"]+"', p)]


def written_problem(draft: Path) -> str | None:
    """Why the draft's written page may not be published: no standard named, or the text breaks the standard; None when it holds."""
    named = draft / STANDARD_FILE
    if not named.exists() or not named.read_text().strip():
        return (f"{named} is missing or empty: the builder writes the path of the page the owner named as the standard there "
                "(recorded in the agreement file with their words), and the written page is held to it")
    try:
        check_written((draft / "index.html").read_text(), Standard.from_page(Path(named.read_text().strip())))
    except BudgetError as e:
        return str(e)
    return None


def publish(draft: Path, served: Path, report: Path) -> None:
    """Copy the read draft over the folder the owner views, once its written page holds the standard and a reader's report clears it."""
    if problem := written_problem(draft):
        raise PublishError(f"{draft} may not be published:\n  {problem}")
    text = report.read_text() if report.exists() else ""
    problems = report_problems(text, fingerprint(draft))
    if problems:
        raise PublishError(f"{report} does not clear {draft}:\n  " + "\n  ".join(problems))
    print(f"reader's report {report}:\n{text}")
    shutil.copytree(draft, served, dirs_exist_ok=True)
    (served / MARKER).write_text(f"{fingerprint(draft)} {report}\n")


if __name__ == "__main__":
    if len(sys.argv) != 4:  # noqa: PLR2004 - the command's three arguments
        raise SystemExit(__doc__)
    publish(*(Path(a) for a in sys.argv[1:]))
