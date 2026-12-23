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
    | objectives 1-2 | "1 & 2 approved" | 2026-12-02 10:50 |
    | toys sketch | "yes, that picture" | 2026-12-02 10:55 |
    | toys | "good, go on" | 2026-12-02 12:10 |

An acceptance of objectives is keyed by the objective numbers the owner's quoted words cover: `objectives 1-2`, `objectives 4`,
`objectives 1-3, 5` (10 Dec 2026). A section is drawn only when every objective it serves lies in an accepted range, so one
part of a page is not held by another part's objectives. The key `objectives` without numbers is refused.

The page the owner named as the standard of density (10 Dec 2026: the written page is held to it, section by section) is
recorded in a fourth table, one row, and `standard_page` refuses the build when it is absent:

    ## Standard

    | What | Page | Owner's words | Time (UTC) |
    |---|---|---|---|
    | standard | /path/to/covariance_forms_explainer.html | "The demo we did for ARFC ... is a pretty good one" | 2026-12-10 18:56 |

Who reads the page, in the owner's own words, and the one message of each section are two more tables. The first-glance check
(`explainer_glance`) hands the reader's description to whoever reads, word for word, and judges each section against its message (22 Dec 2026: a
brief had credited the reader with knowledge the owner had said is missing):

    ## Reader

    | What | Owner's words | Time (UTC) |
    |---|---|---|
    | reader | "someone who knows algebra and has never seen a neural network" | 2026-12-22 00:01 |

    ## Messages

    | Section | Message |
    |---|---|
    | toys | Three toys, each harder for a different reason |

What each quantity of the page is called is one more table: the field's own term, or the owner's where they used one, with its symbol, how it is
computed, and the words the page never uses for it, between commas. The build holds the page to it (`explainer_defined.check_page`):

    ## Quantities

    | Quantity | Symbol | How it is computed | Never called |
    |---|---|---|---|
    | noise variance | s² | the mean squared residual of the training rows | spread, wobble |

The check reads the file; it cannot tell whether a quoted sentence was really said. `agreement_table` prints every
quote with its time at each build, so the owner sees what was recorded in their name.

When the owner agrees to see the page whole instead of section by section (20 Dec 2026: "You keep on pasting figures here"), their quoted
words are recorded in the same table as `whole page`. Every section may then be drawn without its own sketch or turn. It accepts no section:
each one stays NOT ACCEPTED in the banner, and the publish step still refuses the page until the owner has accepted it.

A third table is used only when the owner's own words hand the review of this page's sections to an independent
adjudicator while they are away (10 Dec 2026: "also adjudicate the demo. Individual parts as well."):

    ## Reviewed in the owner's absence

    | What | Adjudication | Owner's words handing over the review | Said (UTC) | Until (UTC) |
    |---|---|---|---|---|
    | curves sketch | adjudications/plan.md | "also adjudicate the demo. Individual parts as well." | 2026-12-10 18:55 | 2026-12-11 08:00 |
    | curves | adjudications/curves.md | "also adjudicate the demo. Individual parts as well." | 2026-12-10 18:55 | 2026-12-11 08:00 |

A row clears its section (or sketch) as an acceptance would, but only while the adjudication file exists, names the
section and its last `Recommendation:` line names `ship` alone, and only until the row's end. It is never an
acceptance: it is printed as not accepted by the owner, and the objectives table cannot be cleared this way.

The same table holds one more kind of row, keyed `objectives <n>-<m>`, only on the owner's own quoted words asking for the
page to be built while they are away (10 Dec 2026), with the time they said it and the time they will look again:

    | objectives 15-23 | none | "Imagine that it's tomorrow morning. You have the whole night." | 2026-12-10 18:55 | 2026-12-11 07:00 |

Until its end the row permits drawing the sections that serve those objectives. It accepts nothing: the objectives stay
NOT ACCEPTED, `agreement_table` prints that first at every build, `not_accepted_lines` hands the same lines to the draft's
banner, and the handover lists them first.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

#: The acceptance that has to exist before any section is drawn (a format fact).
OBJECTIVES = "objectives"
#: A section's agreed picture is accepted under its name with this ending, before the section is drawn (a format fact).
SKETCH = " sketch"
#: The owner agreed to see the page whole, not section by section: an acceptance under this name (a format fact).
WHOLE_PAGE = "whole page"
#: An acceptance (or a review in the owner's absence) of objectives is keyed `objectives <numbers>`, each number `n` or a range `n-m`,
#: joined by commas or "and" (a format fact).
_NUMBERS = re.compile(r"^objectives\s+(\d+(?:\s*-\s*\d+)?(?:\s*(?:,|and)\s*\d+(?:\s*-\s*\d+)?)*)$")
_SPAN = re.compile(r"(\d+)(?:\s*-\s*(\d+))?")
#: How a row says its objective is deliberately not on the page, with the reason after the colon (a format fact).
NOT_SHOWN = re.compile(r"^not shown:?", re.I)
#: The owner's own words are recorded as a quotation (a format fact).
_QUOTE = re.compile(r'"[^"]+"')
#: The heading of the table of sections reviewed while the owner was away (a format fact).
DELEGATED = "reviewed in the owner's absence"
#: Times in the agreement file are UTC, written `YYYY-MM-DD HH:MM` (a format fact).
TIME_FORMAT = "%Y-%m-%d %H:%M"


class Verdict(StrEnum):
    """The adjudicator's recommendation, as its report's `Recommendation:` line writes it (a format fact)."""

    SHIP = "ship"
    FIX_FIRST = "fix-first"
    NEEDS_MORE_DISCOVERY = "needs-more-discovery"


#: An adjudication report's `Recommendation:` line, markdown emphasis and list marks allowed, and the verdicts in it.
_RECOMMENDATION = re.compile(r"^\W*recommendation\b.*$", re.I | re.M)
_VERDICT = re.compile("|".join(v.value for v in Verdict), re.I)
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
class Delegated:
    """A section (or its sketch) reviewed by an independent adjudicator while the owner was away, on the owner's words."""

    report: Path
    words: str  # the owner's quoted words handing the review over
    time: str  # when they said them (UTC)
    until: str  # when the owner said they would look again (UTC): after it the row clears nothing

    def verdict(self) -> Verdict | None:
        """The verdict of the report's last `Recommendation:` line; None when the report is missing, has no such line, or the line names more than one."""
        lines = _RECOMMENDATION.findall(self.report.read_text()) if self.report.exists() else []
        named = {v.lower() for v in _VERDICT.findall(lines[-1])} if lines else set()
        return Verdict(named.pop()) if len(named) == 1 else None

    def live(self, now: datetime) -> bool:
        """Whether the row's end is still ahead at `now`."""
        return now < _utc(self.until)

    def clears(self, now: datetime) -> bool:
        """Whether the row stands in for an acceptance at `now`: a `ship` verdict, before the row's end."""
        return self.verdict() is Verdict.SHIP and self.live(now)


def _utc(text: str) -> datetime:
    return datetime.strptime(text.strip(), TIME_FORMAT).replace(tzinfo=UTC)


def is_objectives_key(key: str) -> bool:
    """Whether a row's key is about the objectives: `objectives` alone (refused) or `objectives <numbers>`."""
    return key == OBJECTIVES or key.startswith(f"{OBJECTIVES} ")


def _not_accepted(key: str) -> str:
    return f"{key}: NOT ACCEPTED by the owner"


def objective_numbers(key: str) -> frozenset[int]:
    """The objective numbers a key like `objectives 12-13` names; empty when it names none (no numbers, or a range that runs backwards)."""
    found = _NUMBERS.match(" ".join(key.lower().split()))
    return frozenset(n for lo, hi in _SPAN.findall(found[1]) for n in range(int(lo), int(hi or lo) + 1)) if found else frozenset()


@dataclass(frozen=True)
class Agreement:
    """The agreement file of one page."""

    objectives: tuple[Objective, ...]
    accepted: dict[str, Acceptance]
    path: Path
    delegated: dict[str, Delegated] = field(default_factory=dict)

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
        delegated = {r[0].strip().lower(): _delegated(r, path) for r in tables.get(DELEGATED, [])}
        return cls(objectives, accepted, path, delegated)

    def cleared(self, now: datetime) -> set[str]:
        """The sections and sketches that stand accepted at `now`: the owner's acceptances and the reviews in their absence that clear."""
        return set(self.accepted) | {k for k, d in self.delegated.items() if d.clears(now)}

    def unaccepted_objective_rows(self) -> list[str]:
        """The objective ranges drawn in the owner's absence that the owner has not since accepted, by the keys of their absence rows."""
        accepted = {n for k in self.accepted for n in objective_numbers(k)}
        return [k for k in self.delegated if is_objectives_key(k) and not (objective_numbers(k) and objective_numbers(k) <= accepted)]

    def not_accepted_lines(self, order: Sequence[str] = ()) -> list[str]:
        """One line per objective range drawn in the owner's absence (`objectives <n>-<m>: NOT ACCEPTED by the owner`), then one naming the sections reviewed in their absence that they have not accepted, in ``order`` (the page's), any others after."""
        lines = [_not_accepted(k) for k in self.unaccepted_objective_rows()]
        sections = [k for k in self.delegated if not is_objectives_key(k) and not k.endswith(SKETCH) and k not in self.accepted]
        sections.sort(key=lambda k: order.index(k) if k in order else len(order))
        if WHOLE_PAGE in self.accepted:
            waiting = [s for s in order if s.lower() not in self.accepted and s.lower() not in self.delegated]
            lines += [f"sections {', '.join(waiting)}: drawn for the owner to judge as one page, NOT ACCEPTED yet"] if waiting else []
        return lines + ([f"sections {', '.join(sections)}: reviewed in the owner's absence, NOT ACCEPTED by the owner"] if sections else [])

    def problems(self, sections: Sequence[str], now: datetime | None = None) -> list[str]:
        """Every reason the page may not be drawn as it stands, for the ids of the sections the builder wants to draw."""
        now = now or datetime.now(UTC)
        served = {s for o in self.objectives for s in o.sections}
        known = served | {f"{s}{SKETCH}" for s in served}
        out = self._objective_problems()
        unquoted = [k for k, a in self.accepted.items() if not _QUOTE.search(a.words)]
        out += [f"'{k}' is marked accepted without the owner's quoted words" for k in unquoted]
        out += [f"section '{s}' serves no objective in the table" for s in sections if s.lower() not in served]
        out += [f"'{k}' is marked accepted but is not a section named in the objectives table" for k in self.accepted if k not in known and k != WHOLE_PAGE and not is_objectives_key(k)]
        out += self._range_problems(self.accepted, "accepted by the owner")
        out += self._coverage_problems(sections, now)
        out += self._delegation_problems(known, sections, now)
        cleared = self.cleared(now)
        waiting = [s for s in sections if s.lower() not in cleared] if WHOLE_PAGE not in self.accepted else []
        out += [
            f"section '{s}': the owner has not accepted its sketch: send a rough one, record their words as '{s.lower()}{SKETCH}'"
            for s in waiting
            if f"{s.lower()}{SKETCH}" not in cleared
        ]
        if len(waiting) > 1:
            out.append(
                f"sections {', '.join(waiting)} all wait for the owner: draw one, have it accepted in their own words, then draw the next"
            )
        return out

    def _objective_problems(self) -> list[str]:
        """Rows of the objectives table that are not complete."""
        out = ["the objectives table has no rows: list what the owner asked for, in their words"] if not self.objectives else []
        for o in self.objectives:
            if not _QUOTE.search(o.words):
                out.append(f'objective {o.number}: no quoted words of the owner ("..."); an objective nobody asked for is not one')
            if not o.sections and not o.not_shown:
                out.append(f"objective {o.number}: name the section that meets it, or write 'not shown: <reason>'")
            if o.sections and not o.number.isdigit():
                out.append(f"objective {o.number}: number it with a whole number, so that a row can name it as 'objectives <n>-<m>'")
        return out

    def _range_problems(self, rows: Mapping[str, object], table: str) -> list[str]:
        """Rows of `table` keyed `objectives ...` that name no objective, or one the objectives table does not have."""
        numbers = {int(o.number) for o in self.objectives if o.number.isdigit()}
        out = []
        for k in (k for k in rows if is_objectives_key(k)):
            named = objective_numbers(k)
            if not named:
                out.append(f"'{k}' in '{table}' names no objective numbers: key the row as 'objectives <n>-<m>', the numbers the owner's quoted words cover"
                           + (" (a row here accepts nothing: the objectives stay the owner's alone)" if table == DELEGATED else ""))
            elif named - numbers:
                out.append(f"'{k}' in '{table}' names objective {', '.join(map(str, sorted(named - numbers)))}, which the objectives table does not have")
        return out

    def _coverage_problems(self, sections: Sequence[str], now: datetime) -> list[str]:
        """A section is drawn only when every objective it serves is accepted by the owner, or is being drawn in their absence on their own words."""
        accepted = {n for k in self.accepted for n in objective_numbers(k)}
        absent = {n for k, d in self.delegated.items() if d.live(now) for n in objective_numbers(k)}
        out = []
        for s in sections:
            lacking = [o.number for o in self.objectives if s.lower() in o.sections and not (o.number.isdigit() and int(o.number) in accepted | absent)]
            if lacking:
                out.append(
                    f"section '{s}' serves objective {', '.join(lacking)}, which the owner has not accepted: send the table, and record their words as "
                    f"'objectives <n>-<m>' in 'Accepted by the owner' (when they are away, only their own words asking for the page to be built "
                    f"while they are away, as a row of '{DELEGATED.capitalize()}' keyed 'objectives <n>-<m>')"
                )
        return out

    def _delegation_problems(self, known: set[str], sections: Sequence[str], now: datetime) -> list[str]:
        """Rows of the absence table that cannot stand in for an acceptance, each with its remedy."""
        out = self._range_problems(self.delegated, DELEGATED)
        out += [f"'{k}' is reviewed in the owner's absence but is not a section named in the objectives table" for k in self.delegated if k not in known and not is_objectives_key(k)]
        for k, d in self.delegated.items():
            if not _QUOTE.search(d.words):
                out.append(f"'{k}' is reviewed in the owner's absence without the owner's quoted words handing the review over")
            if is_objectives_key(k):
                continue  # a row of objectives is the owner's words asking for the page, with no adjudication behind it
            if not d.report.exists():
                out.append(f"'{k}': the adjudication {d.report} does not exist")
            elif k.removesuffix(SKETCH) not in d.report.read_text().lower():
                out.append(f"'{k}': the adjudication {d.report} does not name '{k.removesuffix(SKETCH)}'")
            elif d.verdict() is None:
                out.append(f"'{k}': the adjudication {d.report} has no 'Recommendation: ship|fix-first|needs-more-discovery' line")
        ended = [s for s in sections if s.lower() not in self.accepted and s.lower() in self.delegated and now >= _utc(self.delegated[s.lower()].until)]
        return out + [f"section '{s}': the review in the owner's absence ended at {self.delegated[s.lower()].until}: ask the owner to accept it" for s in ended]


def _delegated(row: list[str], path: Path) -> Delegated:
    if len(row) < 5:  # noqa: PLR2004 - what, adjudication, words, said, until
        msg = f"a row of '{DELEGATED}' needs what, the adjudication file, the owner's words, when said and until when: {row}"
        raise AgreementError(msg)
    report = Path(row[1].strip())
    try:
        _utc(row[3]), _utc(row[4])
    except ValueError as e:
        msg = f"a row of '{DELEGATED}' writes its times as {TIME_FORMAT} (UTC): {row}"
        raise AgreementError(msg) from e
    return Delegated(report if report.is_absolute() else path.parent / report, row[2].strip(), row[3].strip(), row[4].strip())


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


def _rows_under(text: str, heading: str) -> list[list[str]]:
    """The pipe rows under the `#` heading `heading` whose first cell is `heading`, with or without a header row above them."""
    rows, under = [], False
    for line in text.splitlines():
        if line.startswith("#"):
            under = line.lstrip("# ").strip().lower() == heading
        elif under and line.lstrip().startswith("|"):
            cells = [c.replace("\\|", "|").strip() for c in _CELL.split(line.strip().strip("|"))]
            if cells[0].lower() == heading:
                rows.append(cells)
    return rows


#: The row of the "Standard" table that names the page the written page is held to (a format fact).
STANDARD = "standard"


def standard_page(agreement: Path) -> tuple[Path, str]:
    """The page the owner named as the standard, and their quoted words, from the `## Standard` table of the agreement file.

    Raises AgreementError when the table has no `standard` row or the row quotes no words of the owner: nothing is measured against
    a standard nobody named.
    """
    if not agreement.exists():
        msg = f"{agreement} does not exist: list the owner's objectives there before drawing (explainer-page step 0)"
        raise AgreementError(msg)
    rows = _rows_under(agreement.read_text(), STANDARD)
    remedy = "record the page the owner named as the standard, with their words, as a row `| standard | <page> | \"<their words>\" | <time> |` under '## Standard'"
    if not rows or len(rows[0]) < 3 or not rows[0][1].strip():  # noqa: PLR2004 - what, page, owner's words
        msg = f"{agreement} names no standard page for the written page: {remedy}"
        raise AgreementError(msg)
    page, words = rows[0][1].strip(), rows[0][2].strip()
    if not _QUOTE.search(words):
        msg = f"{agreement}: the standard page {page} has no quoted words of the owner: {remedy}"
        raise AgreementError(msg)
    return (Path(page) if Path(page).is_absolute() else agreement.parent / page), words


#: The row of the "Reader" table that says who the page is for (a format fact).
READER = "reader"
#: The heading of the table of the sections' messages (a format fact).
MESSAGES = "messages"


def reader_words(agreement: Path) -> str:
    """The owner's words on who reads the page, without their quotation marks, from the `## Reader` table; raises AgreementError when there are none."""
    rows = _rows_under(agreement.read_text(), READER)
    quoted = _QUOTE.search(rows[0][1]) if rows and len(rows[0]) > 1 else None
    if not quoted:
        msg = (f"{agreement} does not say who reads the page: record the owner's own words as a row `| reader | \"<their words>\" | <time> |` under '## Reader'. "
               "Never describe the reader yourself: what you add is what the owner may lack")
        raise AgreementError(msg)
    return quoted.group(0).strip('"')


def section_messages(agreement: Path, sections: Sequence[str]) -> dict[str, str]:
    """The one message of each of ``sections``, from the `## Messages` table; raises AgreementError naming those without one."""
    held = {r[0].strip().lower(): r[1].strip() for r in _tables(agreement.read_text()).get(MESSAGES, []) if len(r) > 1}
    missing = [s for s in sections if not held.get(s.lower())]
    if missing:
        msg = f"{agreement} has no message for section {', '.join(missing)}: write the one sentence each must give, as agreed (step 1), as a row `| <section> | <message> |` under '## Messages'"
        raise AgreementError(msg)
    return {s: held[s.lower()] for s in sections}


#: The heading of the table of the page's quantities (a format fact).
QUANTITIES = "quantities"


def quantity_names(agreement: Path) -> dict[str, tuple[str, ...]]:
    """Each quantity's one name and the words never used for it, from the `## Quantities` table; raises AgreementError when it has no row, or a row does not say how its quantity is computed."""
    rows = _tables(agreement.read_text()).get(QUANTITIES, [])
    if not rows or any(len(r) < 3 or not r[0] or not r[2] for r in rows):  # noqa: PLR2004 - name, symbol, how it is computed
        msg = (f"{agreement}: {'a quantity does not say how it is computed' if rows else 'the quantities of the page are not listed'}: write one row "
               "`| <the field's own term> | <symbol> | <how it is computed> | <words never used for it> |` a quantity under '## Quantities' (step 1)")
        raise AgreementError(msg)
    bare = lambda text: text.strip(" .*_`\"“”")  # noqa: E731 - a word as the page writes it, without the marks a Markdown table may give it
    return {bare(r[0]): tuple(w for part in re.split("[,;]", r[3]) if re.search(r"\w", w := bare(part)) and w.lower() != "none") if len(r) > 3 else () for r in rows}  # noqa: PLR2004 - the fourth column


def check_agreement(sections: Sequence[str], agreement: Agreement, now: datetime | None = None) -> None:
    """Refuse the page (before anything is drawn) unless the objectives are agreed and at most one section waits for the owner."""
    problems = agreement.problems(sections, now)
    if problems:
        raise AgreementError(f"{agreement.path} does not allow this page:\n  " + "\n  ".join(problems))


def agreement_table(sections: Sequence[str], agreement: Agreement) -> str:
    """What the build read: first each objective range drawn without the owner's acceptance, then each objective's section and, per section on the page, the owner's recorded words and their time."""
    rows = []
    for k in agreement.unaccepted_objective_rows():
        d = agreement.delegated[k]
        rows += [_not_accepted(k), f"  drawn on their words {d.words} ({d.time}), until {d.until}"]
    rows.append("objectives and where each is met:")
    rows += [
        f"  {o.number:>3}  {', '.join(o.sections) if o.sections else 'not shown (' + o.not_shown + ')':<28} {o.text}"
        for o in agreement.objectives
    ]
    rows.append("accepted by the owner:")
    for name in (*([k for k in agreement.accepted if is_objectives_key(k)] or [OBJECTIVES]), *sections):
        a, d = agreement.accepted.get(name.lower()), agreement.delegated.get(name.lower())
        if a:
            rows.append(f"  {name:<28} {a.words} ({a.time})")
        elif d:
            verdict = d.verdict()
            rows.append(
                f"  {name:<28} NOT ACCEPTED BY THE OWNER: reviewed in their absence, {verdict.value if verdict else 'no verdict'} ({d.report}); "
                f"handed over in {d.words} ({d.time}), until {d.until}"
            )
        else:
            rows.append(f"  {name:<28} WAITING for the owner")
    return "\n".join(rows)
