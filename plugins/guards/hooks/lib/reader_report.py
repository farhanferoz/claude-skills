"""The report of an independent reader: what it holds, and why it does not clear a text.

One line for each point, however small:

    - [open] the symbol e is not explained
    - [small] the caption repeats the title => cut it
    - [fixed] the dashed curve is not named
    - [owner] the note is long: "fine as it is"
    - [cut] Results: "The mixtures saw ... from four starts", 40 words => side detail
    - [kept] Results: "The error is ... of y", 12 words => the figure's numbers cannot be read without it

or the line `no points`. An [open] point needs another read, after which it stands as [fixed]. A [small] one needs only its fix,
named after `=>`. A [cut] passage is one that can go: the point is met once its first words are no longer in the text, or stands as [kept] with
the reason after `=>`. A script cannot tell whether a report is honest or a point is small, so whoever publishes prints the report.

Used by explainer-page (explainer_publish.py) and results-note (publish_issue.py).
"""

from __future__ import annotations

import re

#: A point, its state first (a format fact).
POINT = re.compile(r"^- \[(\w+)\] (.+)$", re.MULTILINE)
STATES = {"open", "small", "fixed", "owner", "cut", "kept"}
#: A passage that can go, as the reader quotes it: its first words, three dots and its last words, then its length in words (a format fact).
PASSAGE = re.compile(r'"(.+?)"')
LENGTH = re.compile(r'", (\d+) words')
DOTS = re.compile(r"\.\.\.|\u2026")
MISCOUNT = 2  # a reader's count may be out by this factor


def points(report: str) -> list[tuple[str, str]]:
    """Each point of a report: its state and its words."""
    return POINT.findall(report)


def bare_words(text: str) -> str:
    """The letters and digits of a text in one row, as a reader sees them: no marks, line breaks or addresses of links."""
    return " ".join(re.findall(r"\w+", re.sub(r"\]\([^)\s]*\)", "]", text).lower()))


def still_there(point: str, text: str) -> bool:
    """Whether the passage a [cut] point quotes still stands in ``text``: its first words and, no further on than its length, its last; a point that quotes nothing counts as standing."""
    quoted = PASSAGE.search(point)
    if quoted is None:
        return True
    ends = [re.escape(bare_words(end)) for end in DOTS.split(quoted[1]) if bare_words(end)]
    words = int(length[1]) * MISCOUNT if (length := LENGTH.search(point)) else len(text.split())
    between = rf"\b(?: \w+){{0,{words}}}? "
    return re.search(rf"\b{between.join(ends)}\b", bare_words(text)) is not None


def point_problems(report: str, text: str | None = None, asked: str | None = None) -> list[str]:
    """Why the points of a report do not clear the text it read; empty when they do. With ``text``, the text as it is now, a [cut] point is met once its passage is gone.

    With ``asked``, the text the reader read, a passage that never stood there (words inside a figure) is named too: no script can see whether it is gone.
    """
    found = points(report)
    out = [f"no {'reason' if s == 'kept' else 'fix'} is named after '=>': {p}" for s, p in found if s in ("small", "kept") and not re.search(r"=> *\S", p)]
    out += [f"can go and is still there (cut it, or mark it [kept] with the reason after '=>'): {p}" for s, p in found if s == "cut" and (text is None or still_there(p, text))]
    out += [f"not in the text that was read, a figure's words? (look, then mark it [fixed] or [kept]): {p}" for s, p in found if s == "cut" and asked and not still_there(p, asked)]
    out += [] if found or re.search(r"^no points$", report, re.MULTILINE) else ["it lists no points and does not say 'no points'"]
    out += [f"unknown state [{s}]: {p}" for s, p in found if s not in STATES]
    out += [f"open: {p}" for s, p in found if s == "open"]
    return out + [f"the owner's words are not quoted: {p}" for s, p in found if s == "owner" and not re.search(r'"[^"]+"', p)]
