"""Agreement check for an explainer page: no drawing before the owner agreed the objectives, no second section before
the first is accepted.

Two failures it stops (the two-stage page, 2 Dec 2026): eight sections were drawn although the owner's objectives had
never been listed, and the whole page was handed over unread. The page's builder calls `check_agreement` before it
draws anything. The agreement is one Markdown file beside the page, with two tables:

    ## Objectives

    | # | Objective | Owner's words | Section | Picture |
    |---|---|---|---|---|
    | 1 | Present the toys | "It needs to start with description of toy" | toys | three panels, one per toy |
    | 2 | Compare with a fourth model | "what about ..." | not shown: no stored runs | |

    ## Accepted by the owner

    | What | Owner's words | Time (UTC) |
    |---|---|---|
    | objectives | "1 & 2 approved" | 2026-12-02 10:50 |
    | toys sketch | "yes, that picture" | 2026-12-02 10:55 |
    | toys | "good, go on" | 2026-12-02 12:10 |

The check reads the file; it cannot tell whether a quoted sentence was really said. `agreement_table` prints every
quote with its time at each build, so the owner sees what was recorded in their name.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

#: The acceptance that has to exist before any section is drawn (a format fact).
OBJECTIVES = "objectives"
#: A section's agreed picture is accepted under its name with this ending, before the section is drawn (a format fact).
SKETCH = " sketch"
#: How a row says its objective is deliberately not on the page, with the reason after the colon (a format fact).
NOT_SHOWN = re.compile(r"^not shown:?", re.I)
#: The owner's own words are recorded as a quotation (a format fact).
_QUOTE = re.compile(r'"[^"]+"')
_CELL = re.compile(r"(?<!\\)\|")


class AgreementError(ValueError):
    """The page's objectives are not agreed, or a section is drawn before the one before it was accepted."""


@dataclass(frozen=True)
class Objective:
    """One thing the owner asked the page to do."""

    number: str
    text: str
    words: str
    sections: tuple[str, ...]  # the sections that meet it; empty when it is deliberately not shown
    not_shown: str  # the reason, when no section meets it


@dataclass(frozen=True)
class Acceptance:
    """What the owner said about one section (or the objectives), and when."""

    words: str
    time: str


@dataclass(frozen=True)
class Agreement:
    """The agreement file of one page."""

    objectives: tuple[Objective, ...]
    accepted: dict[str, Acceptance]
    path: Path

    @classmethod
    def load(cls, path: Path) -> Agreement:
        """Read the agreement file; refuses a missing file and an objectives table it cannot read."""
        if not path.exists():
            msg = f"{path} does not exist: list the owner's objectives there, one row each, before drawing (explainer-page step 0)"
            raise AgreementError(msg)
        tables = _tables(path.read_text())
        rows = tables.get("objectives", [])
        objectives = tuple(_objective(r) for r in rows)
        accepted = {
            r[0].strip().lower(): Acceptance(r[1].strip(), r[2].strip() if len(r) > 2 else "")  # noqa: PLR2004 - the third column is the time
            for r in tables.get("accepted by the owner", [])
        }
        return cls(objectives, accepted, path)

    def problems(self, sections: Sequence[str]) -> list[str]:
        """Every reason the page may not be drawn as it stands, for the ids of the sections the builder wants to draw."""
        out = []
        if not self.objectives:
            out.append("the objectives table has no rows: list what the owner asked for, in their words")
        for o in self.objectives:
            if not _QUOTE.search(o.words):
                out.append(
                    f'objective {o.number}: no quoted words of the owner ("..."); an objective nobody asked for is not one'
                )
            if not o.sections and not o.not_shown:
                out.append(f"objective {o.number}: name the section that meets it, or write 'not shown: <reason>'")
        if OBJECTIVES not in self.accepted:
            out.append(
                "the owner has not accepted the objectives table: send it, and record their words in 'Accepted by the owner'"
            )
        unquoted = [k for k, a in self.accepted.items() if not _QUOTE.search(a.words)]
        out += [f"'{k}' is marked accepted without the owner's quoted words" for k in unquoted]
        served = {s for o in self.objectives for s in o.sections}
        out += [f"section '{s}' serves no objective in the table" for s in sections if s.lower() not in served]
        known = served | {OBJECTIVES} | {f"{s}{SKETCH}" for s in served}
        out += [
            f"'{k}' is marked accepted but is not a section named in the objectives table"
            for k in self.accepted
            if k not in known
        ]
        waiting = [s for s in sections if s.lower() not in self.accepted]
        out += [
            f"section '{s}': the owner has not accepted its sketch: send a rough one, record their words as '{s.lower()}{SKETCH}'"
            for s in waiting
            if f"{s.lower()}{SKETCH}" not in self.accepted
        ]
        if len(waiting) > 1:
            out.append(
                f"sections {', '.join(waiting)} all wait for the owner: draw one, have it accepted in their own words, then draw the next"
            )
        return out


def _objective(row: list[str]) -> Objective:
    if len(row) < 4:  # noqa: PLR2004 - number, objective, words, section
        msg = f"an objectives row needs a number, the objective, the owner's words and a section: {row}"
        raise AgreementError(msg)
    number, text, words, section = (c.strip() for c in row[:4])
    if NOT_SHOWN.match(section):
        return Objective(number, text, words, (), NOT_SHOWN.sub("", section).strip())
    return Objective(number, text, words, tuple(s.strip().lower() for s in section.split(",") if s.strip()), "")


def _tables(text: str) -> dict[str, list[list[str]]]:
    """The body rows of the first pipe table under each `##` heading, by the heading's lower-cased text."""
    out: dict[str, list[list[str]]] = {}
    heading, seen_rule = "", False
    for line in text.splitlines():
        if line.startswith("#"):
            heading, seen_rule = line.lstrip("# ").strip().lower(), False
        elif line.lstrip().startswith("|") and heading:
            cells = [c.replace("\\|", "|").strip() for c in _CELL.split(line.strip().strip("|"))]
            if all(re.fullmatch(r":?-+:?", c) for c in cells):
                seen_rule = True
            elif seen_rule:
                out.setdefault(heading, []).append(cells)
    return out


def check_agreement(sections: Sequence[str], agreement: Agreement) -> None:
    """Refuse the page (before anything is drawn) unless the objectives are agreed and at most one section waits for the owner."""
    problems = agreement.problems(sections)
    if problems:
        raise AgreementError(f"{agreement.path} does not allow this page:\n  " + "\n  ".join(problems))


def agreement_table(sections: Sequence[str], agreement: Agreement) -> str:
    """What the build read: each objective's section and, per section on the page, the owner's recorded words and their time."""
    rows = ["objectives and where each is met:"]
    rows += [
        f"  {o.number:>3}  {', '.join(o.sections) if o.sections else 'not shown (' + o.not_shown + ')':<28} {o.text}"
        for o in agreement.objectives
    ]
    rows.append("accepted by the owner:")
    for name in (OBJECTIVES, *sections):
        a = agreement.accepted.get(name.lower())
        rows.append(f"  {name:<28} " + (f"{a.words} ({a.time})" if a else "WAITING for the owner"))
    return "\n".join(rows)
