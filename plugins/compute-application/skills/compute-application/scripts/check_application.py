#!/usr/bin/env python3
"""Check the text of a compute application against its own rules sheet.

    check_application.py <application.toml> [--final]
    check_application.py --facts <facts.md> [--evidence <out.md>]

It checks what a program can decide. The form was saved and holds every field of the sheet, the deadline is ahead, each
answer is inside its limit, each request adds up and stands in its field, the plan fits the people's time, nobody is
named who is not on the application, no web address where the form asks for none, and no note is left over. The title
and the summary hold no name that only we know, each table cell holds one thing, and a stranger has read the text. Vague
phrases that engineers have a term for, and sentences on a bare pronoun, are refused. A colleague's comments were each
judged before the text was changed. For each
measured or published value it checks that the quoted words are in the file named as the source and hold the same
number. Whether those words mean what the application says is for a reader, and so is the case itself.

Items marked as the applicant's own are listed, and refused only with --final. Exit 1 if anything fails, 2 if the sheet
cannot be read.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import html
import math
import re
import sys
import tomllib
import typing
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any

FACT_COLUMNS = ("Fact", "Value", "Basis", "Source", "Find", "Date")
UNIT_PREFIXES = (1, 1e3, 1e-3)  # a source may give ms where the text gives s, or MB where it gives GB
NUMBER = re.compile(r"(?<![\w.])\d+(?:,\d{3})*(?:\.\d+)?")
ADDRESS = re.compile(
    r"https?://\S+|(?<![@\w.-])(?:[\w-]+\.)+(?:com|org|net|io|ai|dev|info|edu|gov|int|eu|uk|de|fr|es|it)\b(?:/\S*)?",
    re.IGNORECASE)
BRACKET = re.compile(r"\[([^\[\]]{1,300})\]|\{([^{}]{1,300})\}")
# Short names that any engineer of a computing centre knows. Another one that the assessor knows, such as the name of the
# machine, goes into `allow`.
KNOWN_SHORT_NAMES = frozenset(["AI", "AMD", "API", "ARM", "CPU", "CUDA", "EU", "GB", "GH200", "GPU", "HPC", "IO", "JAX", "MIT", "ML", "MPI", "MW", "NCCL", "NVIDIA", "NVLink", "PB", "PyTorch", "TB", "UK", "US", "USA"])
SHORT_NAME = re.compile(r"\b(?=\w*[A-Z]\w*[A-Z])\w+\b")
HARDWARE = r"(?:[AHBV]\d00s?|GH200s?|DGX|GPUs?|nodes?|machines?|cluster|supercomputer)"
CLAIMED_AS_OURS = re.compile(rf"\bour (?:own\b[^.|\n]{{0,30}}?\b)?{HARDWARE}\b", re.IGNORECASE)
SECOND_SENTENCE = re.compile(r"[A-Za-z].*?[.!?]\s+(?=[A-Z(\d])")  # a letter first, so that "1. Port" is one thing
CLEAR_VERDICT = re.compile(r"^\W*Verdict\W+CLEAR\b", re.IGNORECASE | re.MULTILINE)
# The reader's two lists. A verdict alone let four unexplained names through, which the same report had listed.
EMPTY_LISTS = {n: re.compile(rf"^\W*{n}\W+none\b", re.IGNORECASE | re.MULTILINE) for n in ("Unexplained", "Doubtful")}
ENGINEERS_TERMS = Path(__file__).parent.parent / "references/engineers_terms.toml"
# A sentence whose subject is a bare pronoun sends the reader back to the sentence before.
BARE_PRONOUN = re.compile(
    r"(?:^|(?<=[.!?] )|(?<=[.!?]\n))(?:It|They|This|These|That|Both)\s+(?:is|are|was|were|has|have|had|does|do|did|can|will|would|"
    r"could|may|must|takes?|gives?|gave|makes?|made|needs?|limits?|covers?|repeats?|stops?|shows?|keeps?|kept|ran|serves?|trained)\b",
    re.MULTILINE)
MOST_BARE_PRONOUNS = 1  # in one field; one alone is a note
STATUS_LABEL = re.compile(r"\((?:all )?(?:calculated|measured|estimated)\b[^)]*\)", re.IGNORECASE)
MOST_STATUS_LABELS = 2  # a third one in the same field: a sentence at its start says it for all
CITATION = re.compile(r"(?:19|20)\d\d[a-z]?$")
LEFTOVERS = {
    "a hidden comment": re.compile(r"<!--"),
    "a note to ourselves": re.compile(
        r"\b(?:TODO|TBC|TBD|XXX|FIXME)\b|\bto be (?:confirmed|filled)\b|\(suggested\b", re.IGNORECASE),
    "a pointer to a text the assessor does not have": re.compile(
        r"\b(?:in|of|see|from|per)\s+(?:the|our|this)\s+(?:\w+\s+)?drafts?\b|\bsee drafts?\b"
        r"|\b(?:last|previous|earlier) form\b", re.IGNORECASE),
}


class Unit(StrEnum):
    CHARACTERS = "characters"
    WORDS = "words"


class Basis(StrEnum):
    MEASURED = "measured"
    PUBLISHED = "published"
    CALCULATED = "calculated"
    PLANNING = "planning"
    RESERVE = "reserve"


class SheetError(ValueError):
    """The rules sheet or the facts file cannot be read as it is."""


@dataclass(frozen=True)
class Programme:
    name: str
    rules_saved: str
    form_saved: str
    form_read_on: dt.date
    judged_by: str
    criteria: tuple[str, ...]
    lead_rule: str
    deadline: dt.datetime | None = None
    rolling: bool = False


@dataclass(frozen=True)
class Text:
    file: str
    read_first: tuple[str, ...]  # the fields that an assessor reads first: title, summary
    our_words: tuple[str, ...]  # names and terms that a stranger does not know
    must_say: tuple[str, ...]  # what makes the project this one, in the words that title and summary each keep
    first_glance: str = ""  # the report of the first-glance reader, in the folder of the sheet
    refuse: tuple[str, ...] = ()
    allow: tuple[str, ...] = ()


@dataclass(frozen=True)
class FormField:
    heading: str
    limit: int = 0
    unit: Unit = Unit.CHARACTERS
    address: bool = False
    applicant: bool = False


@dataclass(frozen=True)
class Named:
    name: str
    why: str


@dataclass(frozen=True)
class Term:
    """A name that the assessor may not know, and the words that say what it is."""

    name: str
    says: str  # in the text, in the paragraph or table row where the name first comes
    link: str = ""  # the address that the text gives, needed for software of ours
    ours: bool = False


@dataclass(frozen=True)
class Time:
    name: str
    months: float
    share: float


@dataclass(frozen=True)
class People:
    facts: str
    on_application: tuple[str, ...]
    working_days_a_month: float = 21
    named: tuple[Named, ...] = ()
    time: tuple[Time, ...] = ()


@dataclass(frozen=True)
class Line:
    step: str
    basis: Basis
    source: str
    what: str = ""
    runs: float = 0
    nodes: float = 1
    each: float = 0
    amount: float = 0
    find: str = ""
    why_this_many: str = ""
    person_days: float = 0

    @property
    def total(self) -> float:
        """A number of runs times nodes times the amount for each, or an amount that could not be counted."""
        return self.amount or self.runs * self.nodes * self.each

    @property
    def is_counted(self) -> bool:
        """Whether the total rests on a repeated unit. One run of an estimated size is an allowance in disguise."""
        return not self.amount and (self.runs > 1 or self.basis is Basis.MEASURED)


@dataclass(frozen=True)
class Request:
    unit: str
    total: float
    stated_in: str
    steps_in: str = ""
    tolerance: float = 0.5
    line: tuple[Line, ...] = ()


@dataclass(frozen=True)
class Figure:
    text: str
    basis: Basis
    source: str
    find: str = ""


@dataclass(frozen=True)
class Feedback:
    """A colleague's comments, and our judgement of each before the text was changed."""

    who: str
    comments: str  # the file of the comments
    judged: str  # the file with a table of Comment, Agree, Why, and a heading "The pattern"
    carried_to: tuple[str, ...]  # the other open applications that the pattern was applied to; [] if there are none


@dataclass(frozen=True)
class Sheet:
    programme: Programme
    text: Text
    field: tuple[FormField, ...]
    people: People
    request: tuple[Request, ...]
    figure: tuple[Figure, ...] = ()
    term: tuple[Term, ...] = ()
    feedback: tuple[Feedback, ...] = ()


def convert(kind: Any, value: Any, where: str) -> Any:
    """`value` as the type `kind`, or a SheetError that says what is wanted at `where`."""
    options = [k for k in typing.get_args(kind) if k is not type(None)]
    if typing.get_origin(kind) is tuple:
        if not isinstance(value, list):
            msg = f"{where} has to be a list"
            raise SheetError(msg)
        return tuple(convert(options[0], v, f"{where}, number {i}") for i, v in enumerate(value, 1))
    kind = options[0] if options else kind
    if dataclasses.is_dataclass(kind):
        return record(kind, value, where)
    if issubclass(kind, StrEnum) and value in list(kind):
        return kind(value)
    if kind is float and type(value) in {int, float} and math.isfinite(value) and value >= 0:
        return float(value)
    if type(value) is kind and not (kind is int and value < 0):
        return value
    wanted = {dt.date: "a date without quotes, such as 2027-01-31", float: "a number, zero or more",
              dt.datetime: "a time with its zone, without quotes, such as 2027-01-31T16:00:00Z"}
    choice = f"one of: {', '.join(kind)}" if issubclass(kind, StrEnum) else wanted.get(kind, f"of type {kind.__name__}")
    msg = f"{where} is {value!r} and has to be {choice}"
    raise SheetError(msg)


def record(kind: Any, table: Any, where: str) -> Any:
    """A record of the class `kind` from a TOML table, with each missing, unknown, or wrong key named."""
    if not isinstance(table, dict):
        msg = f"{where} has to be a table"
        raise SheetError(msg)
    hints = typing.get_type_hints(kind)
    if unknown := table.keys() - hints.keys():
        msg = f"{where} has unknown keys: {', '.join(sorted(unknown))}. Known: {', '.join(hints)}"
        raise SheetError(msg)
    needed = [f.name for f in dataclasses.fields(kind) if f.default is dataclasses.MISSING]
    if missing := [name for name in needed if name not in table]:
        msg = f"{where} lacks {', '.join(missing)}"
        raise SheetError(msg)
    return kind(**{k: convert(hints[k], v, f"{where}, {k}") for k, v in table.items()})


@dataclass
class Report:
    """The findings, in the order in which they were made."""

    failures: list[str] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)

    def check(self, passed: bool, text: str) -> bool:
        """Record `text` as passed or failed, and return `passed`."""
        self.lines.append(("ok    " if passed else "FAIL  ") + text)
        if not passed:
            self.failures.append(text)
        return passed

    def note(self, text: str) -> None:
        """Record something the writer has to judge."""
        self.lines.append("note  " + text)


def squeeze(text: str) -> str:
    return " ".join(text.split())


def sections(markdown: str) -> dict[str, str]:
    """The text under each `## ` heading. A heading used twice is an error, since one would hide the other."""
    out: dict[str, str] = {}
    for chunk in re.split(r"^## ", markdown, flags=re.MULTILINE)[1:]:
        heading, _, body = chunk.partition("\n")
        if heading.strip() in out:
            msg = f"the heading '{heading.strip()}' is used twice: give each field its own"
            raise SheetError(msg)
        out[heading.strip()] = body.strip()
    return out


def length(body: str, unit: Unit) -> int:
    """Length as a form counts it. A line break counts as two characters, as browsers send it."""
    return len(body.split()) if unit is Unit.WORDS else len(body) + body.count("\n")


def table(markdown: str) -> list[dict[str, str]]:
    """The rows of every Markdown table in `markdown`, each keyed by its table's own header."""
    rows: list[dict[str, str]] = []
    header: list[str] = []
    for line in markdown.splitlines():
        if not line.strip().startswith("|"):
            header = []
            continue
        cells = [c.strip() for c in line.strip().removeprefix("|").removesuffix("|").split("|")]
        if not header:
            header = [c.capitalize() for c in cells]
        elif len(cells) != len(header):
            msg = f"a table row has {len(cells)} cells for {len(header)} columns (a '|' inside a cell?): {line[:80]}"
            raise SheetError(msg)
        elif not all(re.fullmatch(r":?-+:?", c) for c in cells):
            rows.append(dict(zip(header, cells, strict=True)))
    return rows


def numbers(text: str) -> list[str]:
    return [n.replace(",", "") for n in NUMBER.findall(text)]


def agrees(shown: str, value: float) -> bool:
    """Whether `value`, rounded to the decimals of `shown`, is the number shown."""
    decimals = len(shown.partition(".")[2])
    return abs(float(shown) - value) <= 0.5 * 10**-decimals + 1e-9


def unproven(basis: Basis, source: str, find: str, claim: str) -> str | None:
    """Why `source` does not carry `claim`, or None. Our own calculation or plan has only to be written down."""
    if basis not in {Basis.MEASURED, Basis.PUBLISHED}:
        return None if source else "its calculation is not given"
    if basis is Basis.PUBLISHED and ADDRESS.match(source):
        return None  # the caller says that a page on the web was not looked up
    path = Path(source)
    if not path.is_absolute() or not path.is_file():
        return f"its source is not a file here: '{source}'"
    try:
        text = path.read_text()
    except UnicodeDecodeError:
        return f"{path.name} is not a text file: name the text it was read into"
    if not re.search(r"[A-Za-z]{2}", find) or squeeze(find) not in squeeze(text):
        return f"the words '{find}' are not in {path}"
    held = [float(n) * s for n in numbers(find) for s in UNIT_PREFIXES]
    lost = [n for n in numbers(claim) if not any(agrees(n, h) for h in held)]
    return f"the quoted words '{find}' do not hold {', '.join(lost)}" if lost else None


def check_programme(programme: Programme, fields: tuple[FormField, ...], report: Report, now: dt.datetime) -> None:
    for name in ("judged_by", "criteria", "lead_rule"):
        report.check(bool(getattr(programme, name)), f"rules sheet: {name} is filled in")
    report.check(Path(programme.rules_saved).is_file(), "the programme's rules are saved")
    if report.check(Path(programme.form_saved).is_file(), "the real form was opened and its pages saved"):
        page = Path(programme.form_saved).read_text(errors="replace").replace("\\/", "/")  # JSON writes a slash as \/
        form = squeeze(html.unescape(page)).lower()
        absent = [f.heading for f in fields if squeeze(f.heading).lower() not in form]
        report.check(not absent, "every field of the sheet is in the saved form" + (f", but not {absent}" * bool(absent)))
    report.check(programme.form_read_on <= now.date(), f"the form was read on {programme.form_read_on}, not later")
    if programme.deadline:
        if programme.deadline.tzinfo is None:
            msg = f"[programme], deadline {programme.deadline} has no zone: write it as 2027-01-31T16:00:00Z"
            raise SheetError(msg)
        report.check(programme.deadline > now, f"the deadline is ahead: {programme.deadline:%d %B %Y %H:%M %Z}")
    else:
        report.check(programme.rolling, "the programme has a deadline, or is marked as rolling")


def check_fields(fields: tuple[FormField, ...], answers: dict[str, str], final: bool, report: Report) -> None:
    for f in fields:
        body = answers.get(f.heading, "")
        if f.applicant and (not body or BRACKET.search(body)):
            if final:
                report.check(False, f"'{f.heading}' is the applicant's and still open")
            else:
                report.note(f"'{f.heading}' is left for the applicant")
            continue
        if not report.check(bool(body), f"'{f.heading}' has an answer"):
            continue
        size = length(body, f.unit)
        if f.limit:
            report.check(size <= f.limit, f"'{f.heading}': {size:,} {f.unit} of {f.limit:,}")
        else:
            report.note(f"'{f.heading}': {size:,} {f.unit}, and the form states no limit")
    for heading in answers.keys() - {f.heading for f in fields}:
        report.check(False, f"'{heading}' is a section of the text and not a field of the form")


def is_note(bracketed: str) -> bool:
    """Whether a bracket holds words for ourselves, and not a unit, an interval, or a citation."""
    return bool(re.search(r"[A-Za-z]{3}", bracketed)) and not CITATION.search(bracketed.strip())


def check_leftovers(text: Text, fields: tuple[FormField, ...], answers: dict[str, str], report: Report) -> None:
    kinds = {f.heading: f for f in fields}
    refused = {f"a refused phrase ('{p}')": re.compile(re.escape(p), re.IGNORECASE) for p in text.refuse}
    for heading, body in answers.items():
        kind = kinds.get(heading, FormField(heading))
        if kind.applicant:
            continue
        found = [(why, m) for why, p in {**LEFTOVERS, **refused}.items() for m in p.finditer(body)]
        found += [("a bracketed note", m) for m in BRACKET.finditer(body) if is_note(m[1] or m[2])]
        if not kind.address:
            found += [("a web address, which this field does not ask for", m) for m in ADDRESS.finditer(body)]
        found += [("a machine called ours: name its owner and our access to it, or put the phrase into allow if it is ours", m)
                  for m in CLAIMED_AS_OURS.finditer(body)]
        for why, m in found:
            around = squeeze(body[max(0, m.start() - 30) : m.end() + 30])
            report.check(False, f"'{heading}' holds {why}: ...{around}...")


def check_first_reading(text: Text, folder: Path, answers: dict[str, str], cleared: dict[str, str], final: bool,
                        report: Report) -> None:
    """What a program can see of whether a stranger follows the text at the first reading."""
    report.check(bool(text.read_first), "the sheet names the fields that an assessor reads first")
    report.check(any(w.strip() for w in text.must_say), "the sheet says what title and summary must keep (must_say)")
    for heading in text.read_first:
        if not report.check(heading in answers, f"'{heading}', read first, is a field of the text"):
            continue
        body = cleared[heading]
        ours = [w for w in text.our_words if re.search(rf"\b{re.escape(w)}\b", body, re.IGNORECASE)]
        short = {w for w in SHORT_NAME.findall(body) if w.removesuffix("s") not in KNOWN_SHORT_NAMES and w.isalnum()}
        for word in (w for w in text.must_say if w.strip() and w.lower() not in body.lower()):
            report.check(False, f"'{heading}' has lost '{word}', which makes the project what it is (must_say)")
        for word in dict.fromkeys([*ours, *sorted(short)]):
            report.check(False, f"'{heading}' holds '{word}', which a stranger does not know: say what it is or does")
    for heading, body in cleared.items():
        rows = [line for line in body.splitlines() if line.strip().startswith("|")]
        for cell in (c for row in rows for c in row.split("|") if SECOND_SENTENCE.search(c)):
            report.check(False, f"'{heading}' has a table cell with more than one sentence: {squeeze(cell)[:70]}...")
    read = folder / text.first_glance
    said = read.read_text() if text.first_glance and read.is_file() else ""
    clear = bool(CLEAR_VERDICT.search(said))
    if clear or final:
        report.check(clear, "a stranger read the text and found it clear (first_glance, 'Verdict: CLEAR')")
        for name, pattern in EMPTY_LISTS.items():
            report.check(bool(pattern.search(said)), f"the stranger's list is empty ('{name}: none'): mend what it names, and have the mended parts read again")
    else:
        report.note("no first-glance read with 'Verdict: CLEAR' yet: it comes before the read in the assessor's role")


def check_wording(cleared: dict[str, str], report: Report) -> None:
    """What a program can see of vague wording: everyday phrases, sentences on a bare pronoun, a label on each number."""
    terms = tomllib.loads(ENGINEERS_TERMS.read_text())["terms"]
    for heading, body in cleared.items():
        for phrase, term in terms.items():
            if found := re.search(rf"\b{phrase}\b", body, re.IGNORECASE):
                report.check(False, f"'{heading}' says '{found[0]}': an engineer writes '{term}'")
        bare = [f"'{heading}' has a sentence that starts on a bare pronoun: name the thing: {squeeze(body[m.start():m.start() + 60])}..."
                for m in BARE_PRONOUN.finditer(body)]
        for text in bare:
            report.check(False, text) if len(bare) > MOST_BARE_PRONOUNS else report.note(text)
        labels = STATUS_LABEL.findall(body)
        report.check(len(labels) <= MOST_STATUS_LABELS,
                     f"'{heading}' labels {len(labels)} numbers as measured or calculated: more than {MOST_STATUS_LABELS}, and one sentence says it for the field")


def check_feedback(feedback: tuple[Feedback, ...], folder: Path, report: Report) -> None:
    """Each comment was judged, with a reason, before the text was changed, and its pattern was looked for elsewhere."""
    for given in feedback:
        report.check((folder / given.comments).is_file(), f"the comments of {given.who} are saved ({given.comments})")
        judged = folder / given.judged
        if not report.check(judged.is_file(), f"the comments of {given.who} are judged one by one ({given.judged})"):
            continue
        said = judged.read_text()
        rows = [r for r in table(said) if {"Comment", "Agree", "Why"} <= r.keys()]
        report.check(bool(rows), f"{given.judged} has a table with the columns Comment, Agree, Why")
        for row in (r for r in rows if not (r["Agree"] and r["Why"])):
            report.check(False, f"{given.judged}: no verdict or no reason for '{row['Comment'][:60]}'")
        report.check(any("pattern" in heading.lower() for heading in sections(said)), f"{given.judged} says what the comments have in common (a heading with 'pattern')")
        report.note(f"the pattern of {given.who}'s comments was carried to: {', '.join(given.carried_to) or 'no other open application'}")


def check_names(terms: tuple[Term, ...], text: Text, answers: dict[str, str], cleared: dict[str, str], report: Report) -> None:
    """Every name in the text is one that an engineer knows, or is explained where it first comes."""
    whole = "\n".join(answers.values())
    passages_in_order = [p for body in answers.values() for p in re.split(r"\n\s*\n|\n(?=\||[-*] |\d+\. )", body)]
    declared = {t.name.lower() for t in terms}
    for term in terms:
        word = re.compile(rf"(?<!\w){re.escape(term.name)}(?!\w)", re.IGNORECASE)
        first = next((p for p in passages_in_order if word.search(p)), None)
        if first is None:
            report.note(f"'{term.name}' has a [[term]] and is not in the text")
            continue
        report.check(bool(term.says.strip()) and squeeze(term.says).lower() in squeeze(first).lower(),
                     f"'{term.name}' is explained where it first comes ('{term.says}'): ...{squeeze(first)[:80]}...")
        report.check(bool(term.link) or not term.ours, f"'{term.name}' is ours: its [[term]] gives the link to its code or page")
        report.check(term.link in whole, f"the text gives the link of '{term.name}' ({term.link})")
    open_text = re.sub(ADDRESS, " ", "\n".join(cleared.values()))
    known = {k.lower() for k in KNOWN_SHORT_NAMES} | declared
    parts = {w for name in declared for w in re.findall(r"\w+", name)}
    unknown = [w for w in SHORT_NAME.findall(open_text) if w.lower().removesuffix("s") not in known and w.lower() not in known | parts]
    unknown += [w for w in text.our_words if w.lower() not in declared and re.search(rf"(?<!\w){re.escape(w)}(?!\w)", open_text, re.IGNORECASE)]
    for word in dict.fromkeys(unknown):
        report.check(False, f"the text holds the name '{word}' and nothing shows that it is explained: say what it is where it first comes and "
                            "add a [[term]], or add it to allow if any engineer of the centre knows it")


def name_parts(name: str) -> set[str]:
    """The parts of a name that point to a person: first names and surnames, not titles or particles."""
    return {p for p in re.findall(r"[\w'-]+", name) if p[0].isupper() and p not in {"Dr", "Prof", "Professor"}}


def check_people(people: People, facts: str, whole: str, report: Report) -> None:
    known = [row["Name"] for row in table(sections(facts).get("People", "")) if row.get("Name")]
    report.check(bool(known), "the facts file has a `## People` table with a Name column")
    report.check(bool(people.on_application), "somebody is on the application")
    allowed = [*people.on_application, *(n.name for n in people.named)]
    for name in allowed:
        report.check(name in known, f"{name} is in the facts file")
    for entry in people.named:
        report.check(bool(entry.why), f"a reason is given for naming {entry.name}")
    for t in people.time:
        report.check(t.name in people.on_application, f"{t.name}, whose time is counted, is on the application")
        report.check(0 < t.share <= 1, f"{t.name} gives a share of {t.share:g} of full time")
    free = set().union(*map(name_parts, allowed))
    for name in known:
        found = {p for p in name_parts(name) - free if re.search(rf"\b(?:{re.escape(p)}|{re.escape(p.upper())})\b", whole)}
        if found:
            report.check(False, f"{name} is named ({', '.join(sorted(found))}) and is not on this application")


def passages(step: str, body: str) -> list[str]:
    """The table rows that start with `step`, or else the sentences that name it."""
    rows = [r for r in body.splitlines() if r.startswith("|") and r.split("|")[1].strip(" *").lower() == step.lower()]
    return rows or [s for s in re.split(r"(?<=[.!?])\s+|\n", body) if re.search(rf"\b{re.escape(step)}\b", s, re.IGNORECASE)]


def check_request(request: Request, answers: dict[str, str], report: Report) -> None:
    unit, steps = request.unit, dict.fromkeys((line.step for line in request.line), 0.0)
    for line in request.line:
        label = f"{unit}, {line.step}{', ' if line.what else ''}{line.what}"
        steps[line.step] += line.total
        report.check(line.total > 0, f"{label}: {line.total:,.10g}, {line.basis}")
        if line.basis is Basis.RESERVE:
            report.check(bool(line.source), f"{label}: the size of the reserve is explained")
            continue
        why = unproven(line.basis, line.source, line.find, "" if line.amount else f"{line.each:.10g}")
        report.check(why is None, f"{label}: the unit has its source" + (f", but {why}" if why else ""))
        if not line.amount:
            report.check(bool(line.why_this_many), f"{label}: why {line.runs:g} and not fewer")
    total = sum(steps.values())
    report.check(abs(total - request.total) <= request.tolerance,
                 f"{unit}: the lines add up to {total:,.10g}, the request is {request.total:,.10g}")
    stated = numbers(answers.get(request.stated_in, ""))
    report.check(any(agrees(n, request.total) for n in stated),
                 f"{unit}: the field '{request.stated_in}' gives {request.total:,.10g}")
    if request.steps_in:
        for step, amount in steps.items():
            shown = [n for p in passages(step, answers.get(request.steps_in, "")) for n in numbers(p)]
            report.check(any(agrees(n, amount) for n in shown),
                         f"{unit}: '{request.steps_in}' gives {step} as {amount:,.10g}")
    else:
        report.note(f"{unit}: the steps are not compared with the text (no `steps_in`)")
    reserve = sum(line.total for line in request.line if line.basis is Basis.RESERVE)
    loose = sum(line.total for line in request.line if line.basis is not Basis.RESERVE and not line.is_counted)
    if total:
        report.note(f"{unit}: {reserve / total:.0%} is reserve, and {loose / total:.0%} is a lump with no number of runs. "
                    "An assessor cuts these first")


def check_plan(people: People, requests: tuple[Request, ...], report: Report) -> None:
    needed = sum(line.person_days for r in requests for line in r.line)
    have = sum(t.months * t.share for t in people.time) * people.working_days_a_month
    report.check(needed > 0, "the plan says how many working days its steps take")
    report.check(needed <= have, f"the plan takes {needed:.0f} working days, the people have {have:.0f}")


def check_figures(figures: tuple[Figure, ...], answers: dict[str, str], report: Report) -> None:
    whole = squeeze("\n".join(answers.values()))
    for f in figures:
        report.check(squeeze(f.text) in whole, f"figure '{f.text}' is in the text")
        why = unproven(f.basis, f.source, f.find, f.text)
        report.check(why is None, f"figure '{f.text}' has its source" + (f", but {why}" if why else ""))
    report.note(f"{len(figures)} figures are listed with a source, the text holds {len(numbers(whole))} numbers")


def fact_rows(facts: str) -> list[dict[str, str]]:
    return [row for row in table(facts) if "Fact" in row]


def check_facts(facts: str, report: Report) -> None:
    """Every row of a table with a Fact column: complete, dated, and carried by its source."""
    rows, unread = fact_rows(facts), []
    report.check(bool(rows), f"the facts file has a table with the columns {', '.join(FACT_COLUMNS)}")
    for row in rows:
        label = f"fact '{row['Fact']}'"
        if missing := [c for c in FACT_COLUMNS if c not in row or (c != "Find" and not row[c])]:
            report.check(False, f"{label} lacks {', '.join(missing)}")
            continue
        basis, source = convert(Basis, row["Basis"], f"{label}, Basis"), row["Source"].strip("`")
        why = unproven(basis, source, row["Find"].strip("`"), row["Value"])
        report.check(why is None, f"{label} has its source" + (f", but {why}" if why else ""))
        if basis is Basis.PUBLISHED and ADDRESS.match(source):
            unread.append(f"{row['Fact']} ({row['Date']})")
    if unread:
        report.note(f"read on the web on the date given, and not looked up here: {'; '.join(unread)}")


def evidence(facts: str) -> str:
    """The fact tables alone, for a reader outside the team: no people, no rulings, no applications."""
    lines = ["| " + " | ".join(FACT_COLUMNS) + " |", "|" + "---|" * len(FACT_COLUMNS)]
    return "\n".join(lines + ["| " + " | ".join(row[c] for c in FACT_COLUMNS) + " |" for row in fact_rows(facts)]) + "\n"


def check(config: Path, now: dt.datetime, *, final: bool = False) -> Report:
    """All checks of the application whose rules sheet is `config`. Paths in the sheet start at its own folder."""
    report = Report()
    sheet: Sheet = record(Sheet, tomllib.loads(config.read_text()), "the sheet")
    answers = sections((config.parent / sheet.text.file).read_text())
    facts = (config.parent / sheet.people.facts).read_text()
    cleared = dict(answers)  # the text without the phrases that the writer let pass
    for phrase in sheet.text.allow:
        cleared = {h: b.replace(phrase, "") for h, b in cleared.items()}
    check_programme(sheet.programme, sheet.field, report, now)
    check_fields(sheet.field, answers, final, report)
    check_leftovers(sheet.text, sheet.field, cleared, report)
    check_first_reading(sheet.text, config.parent, answers, cleared, final, report)
    check_wording(cleared, report)
    check_feedback(sheet.feedback, config.parent, report)
    check_names(sheet.term, sheet.text, answers, cleared, report)
    check_people(sheet.people, facts, "\n".join(cleared.values()), report)
    for request in sheet.request:
        check_request(request, answers, report)
    check_plan(sheet.people, sheet.request, report)
    check_figures(sheet.figure, answers, report)
    check_facts(facts, report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path, help="application.toml, or a facts file with --facts")
    parser.add_argument("--final", action="store_true", help="refuse what is still open for the applicant")
    parser.add_argument("--facts", action="store_true", help="check a facts file on its own")
    parser.add_argument("--evidence", type=Path, help="with --facts: write the fact tables alone to this file")
    args = parser.parse_args()
    try:
        if args.facts:
            report, facts = Report(), args.file.read_text()
            check_facts(facts, report)
            if args.evidence:
                args.evidence.write_text(evidence(facts))
        else:
            report = check(args.file, dt.datetime.now(dt.UTC), final=args.final)
    except (SheetError, OSError, tomllib.TOMLDecodeError) as error:
        print(f"cannot check {args.file}: {error}", file=sys.stderr)
        return 2
    print("\n".join(report.lines))
    print(f"\n{len(report.failures)} failure(s)")
    return 1 if report.failures else 0


if __name__ == "__main__":
    sys.exit(main())
