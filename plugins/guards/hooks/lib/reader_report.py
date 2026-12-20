"""The report of an independent reader: what it holds, and why it does not clear a text.

One line for each point, however small:

    - [open] the symbol e is not explained
    - [small] the caption repeats the title => cut it
    - [fixed] the dashed curve is not named
    - [owner] the note is long: "fine as it is"

or the line `no points`. An [open] point needs another read, after which it stands as [fixed]. A [small] one needs only its fix,
named after `=>`. A script cannot tell whether a report is honest or a point is small, so whoever publishes prints the report.

Used by explainer-page (explainer_publish.py) and results-note (publish_issue.py).
"""

from __future__ import annotations

import re

#: A point, its state first (a format fact).
POINT = re.compile(r"^- \[(\w+)\] (.+)$", re.MULTILINE)
STATES = {"open", "small", "fixed", "owner"}


def points(report: str) -> list[tuple[str, str]]:
    """Each point of a report: its state and its words."""
    return POINT.findall(report)


def point_problems(report: str) -> list[str]:
    """Why the points of a report do not clear the text it read; empty when they do."""
    found = points(report)
    out = [f"no fix is named after '=>': {p}" for s, p in found if s == "small" and not re.search(r"=> *\S", p)]
    out += [] if found or re.search(r"^no points$", report, re.MULTILINE) else ["it lists no points and does not say 'no points'"]
    out += [f"unknown state [{s}]: {p}" for s, p in found if s not in STATES]
    out += [f"open: {p}" for s, p in found if s == "open"]
    return out + [f"the owner's words are not quoted: {p}" for s, p in found if s == "owner" and not re.search(r'"[^"]+"', p)]
