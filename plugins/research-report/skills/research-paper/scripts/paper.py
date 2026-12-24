#!/usr/bin/env python3
"""A paper's agreed pages, its claims and its text, held against each other. Every command reads `paper.toml`.

  paper.py status                              every page and its state, lapsed claims, messages by kind of evidence
  paper.py agree PAGE --words "..." [--condition "..."]   keep the page as the author agreed to it
  paper.py done PAGE N                         condition N of that agreement is met
  paper.py diff PAGE                           what changed in the page since it was agreed
  paper.py check                               the text against paper.toml and the claims; exit 1 on a refusal
  paper.py cleared CLAIM... --report FILE      a fresh reader has read these claims; FILE quotes their words
  paper.py refs [--fetch ID]                   the bibliography against Crossref, arXiv and OpenAlex, or one entry fetched
  paper.py compare OLD NEW                     a text before and after a rewrite
  paper.py skeleton [FILE]                     the first sentence of every paragraph
  paper.py plan-config                         the settings file for research-plan's builder, beside the text

`--folder` names the paper's folder (default: here); `--settings` the file that says where the library is.
"""

from __future__ import annotations

import argparse
import csv
import difflib
import fnmatch
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from functools import cached_property
from pathlib import Path

import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bibliography
import library
import wording

ASSETS = Path(__file__).resolve().parents[1] / "assets"
PLACEHOLDER = re.compile(r"\\todo\b|\bTODO\b|\bTBD\b|\bFIXME\b|\bXX+\b|\?\?|lorem ipsum|\[(?:CITE|REF|citation needed)\]")
# alone in its column: in a paper of two columns the other column's text stands on the same line, and a draft may number its lines
REFERENCES_HEADING = re.compile(r"(?:^|\f|[ ]{3,})[ ]*(?:\d+\.?\s+)?(?:References|REFERENCES|Bibliography|BIBLIOGRAPHY)(?=[ ]{3,}|\s*$)", re.MULTILINE)
UNKNOWN = "unknown"  # what a venue file says of a rule nobody has read yet
STATE_FOLDER = ".paper"


class PaperError(Exception):
    """A setting or a request that cannot be carried out; the message names the remedy."""


@dataclass(frozen=True)
class Page:
    name: str
    stage: int
    path: Path


@dataclass(frozen=True)
class Claim:
    """One row of the register. `against`: the rows of the other sides of a comparison."""

    id: str
    message: int
    kind: str
    says: str
    source: Path
    find: str
    against: tuple[str, ...] = ()
    names: tuple[str, ...] = ()  # numbers of `says` that name a thing and report nothing: the 90 of "90% interval"
    new: str = ""
    weakest: str = ""
    weak: bool = False
    size: str = ""
    cause: str = ""
    mend: str = ""
    dropped: str = ""  # the author's own words that took a weak result out
    narrows: str = ""  # the claim that was narrowed in the same step


@dataclass
class Report:
    """What a check found. Only `refused` fails it."""

    refused: list[str] = field(default_factory=list)
    listed: list[str] = field(default_factory=list)
    not_checked: list[str] = field(default_factory=list)


def read_toml(path: Path, remedy: str) -> dict:
    if not path.is_file():
        msg = f"{path} is not there. {remedy}"
        raise PaperError(msg)
    try:
        return tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as error:
        msg = f"{path} cannot be read: {error}"
        raise PaperError(msg) from error


class Paper:
    """The paper's folder: its settings, its claims, and what was agreed (`.paper/state.json`, `.paper/agreed/`)."""

    def __init__(self, folder: Path, settings: Path) -> None:
        self.folder = folder.resolve()
        self.settings_path = settings
        self.config = read_toml(self.folder / "paper.toml", f"Copy {ASSETS / 'paper.example.toml'} there and fill it in.")
        self.state_path = self.folder / STATE_FOLDER / "state.json"
        self.state = json.loads(self.state_path.read_text()) if self.state_path.is_file() else {"pages": {}, "claims": {}}

    def path(self, name: str) -> Path:
        return Path(os.path.normpath(self.folder / Path(name).expanduser()))

    def save(self) -> None:
        self.state_path.parent.mkdir(exist_ok=True)
        self.state_path.write_text(json.dumps(self.state, indent=1, ensure_ascii=False) + "\n")

    @cached_property
    def pages(self) -> list[Page]:
        rows = [Page(p["name"], p["stage"], self.path(p["path"])) for p in self.config.get("page", [])]
        return sorted(rows, key=lambda p: p.stage)

    def page(self, name: str) -> Page:
        if found := next((p for p in self.pages if p.name == name), None):
            return found
        msg = f"paper.toml lists no page {name!r}; it lists: {', '.join(p.name for p in self.pages) or 'none'}."
        raise PaperError(msg)

    @cached_property
    def claims(self) -> list[Claim]:
        path = self.path(self.config.get("claims", "claims.toml"))
        rows = read_toml(path, f"Begin it at stage 2 from {ASSETS / 'claims.example.toml'}.").get("claim", [])
        try:
            claims = [_claim(r, self.path(r["source"])) for r in rows]
        except (TypeError, KeyError) as error:
            msg = f"{path}: a claim has a field it should not have, or lacks one: {error}. The fields: {ASSETS / 'claims.example.toml'}."
            raise PaperError(msg) from error
        if repeated := sorted({c.id for c in claims if sum(d.id == c.id for d in claims) > 1}):
            msg = f"{path}: two claims are called {', '.join(repeated)}. Give each its own id."
            raise PaperError(msg)
        return claims

    @cached_property
    def text(self) -> str:
        return whole_text(self.path(self.config["text"]))

    @cached_property
    def flat_text(self) -> str:
        return wording.flat(self.text)

    @cached_property
    def library(self) -> library.Settings | None:
        return library.load_settings(self.settings_path) if self.settings_path.is_file() else None

    @cached_property
    def author_rules(self) -> dict:
        """The standing rules of the author whose voice the paper has. They stay in the library: no second copy here."""
        return library.author_file(self.library, self.config.get("voice")) if self.library else {}

    @cached_property
    def refusals(self) -> list[dict]:
        return [*self.author_rules.get("refuse", []), *self.config.get("refuse", [])]

    @cached_property
    def venue(self) -> dict:
        name = self.config.get("venue", "")
        if not name:
            return {}
        in_library = self.library.library / "venues" / name if self.library else None
        path = in_library if in_library and in_library.is_file() else self.path(name)
        return read_toml(path, f"Copy {ASSETS / 'venue.example.toml'} there; a rule nobody has read yet is `{UNKNOWN}`.")


def _claim(row: dict, source: Path) -> Claim:
    against = row.get("against", [])
    sides = (against,) if isinstance(against, str) else tuple(against)
    return Claim(**{**row, "source": source, "against": sides, "names": tuple(row.get("names", []))})


def whole_text(path: Path) -> str:
    """A text with the files it takes in by \\input or \\include."""
    if not path.is_file():
        msg = f"{path} is not there. Correct `text` in paper.toml."
        raise PaperError(msg)

    def taken_in(m: re.Match[str]) -> str:
        part = path.parent / m[1]
        part = part if part.suffix else part.with_suffix(".tex")
        return whole_text(part) if part.is_file() else m[0]

    return re.sub(r"(?<!%)\\(?:input|include)\{([^}]+)\}", taken_in, path.read_text())


def digest(*parts: str) -> str:
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


# --- agreed pages


def agreed_copy(paper: Paper, page: Page) -> Path:
    return paper.folder / STATE_FOLDER / "agreed" / f"{page.name}{page.path.suffix}"


def page_state(paper: Paper, page: Page) -> str:
    if page.name not in paper.state["pages"]:
        return "not agreed" if page.path.is_file() else "not begun"
    if not page.path.is_file():
        return f"agreed, but {page.path} is gone"
    same = page.path.read_bytes() == agreed_copy(paper, page).read_bytes()
    return "agreed" if same else f"CHANGED since it was agreed: paper.py diff {page.name}"


def agree(paper: Paper, name: str, words: str, conditions: list[str]) -> str:
    page = paper.page(name)
    if not words.strip():
        msg = "--words is empty. Give the author's own words that are the yes."
        raise PaperError(msg)
    if not page.path.is_file():
        msg = f"{page.path} is not there, so nobody can have agreed to it. Correct its path in paper.toml, or write the page."
        raise PaperError(msg)
    if earlier := [p.name for p in paper.pages if p.stage < page.stage and p.name not in paper.state["pages"]]:
        msg = f"{name} rests on pages that are not agreed: {', '.join(earlier)}. Take those to the author first."
        raise PaperError(msg)
    copy = agreed_copy(paper, page)
    copy.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(page.path, copy)
    before = paper.state["pages"].get(name, {}).get("conditions", [])
    still_open = [c for c in before if not c["done"]]
    paper.state["pages"][name] = {
        "words": words,
        "when": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "conditions": still_open + [{"text": c, "done": False} for c in conditions],
    }
    paper.save()
    return f"{name}: agreed, copy kept in {copy}"


def condition_done(paper: Paper, name: str, number: int) -> str:
    conditions = paper.state["pages"].get(paper.page(name).name, {}).get("conditions", [])
    if not 1 <= number <= len(conditions):
        msg = f"{name} has {len(conditions)} condition(s); `paper.py status` numbers them."
        raise PaperError(msg)
    conditions[number - 1]["done"] = True
    paper.save()
    return f"{name}: condition {number} met"


def page_diff(paper: Paper, name: str) -> str:
    page = paper.page(name)
    copy = agreed_copy(paper, page)
    if not copy.is_file():
        msg = f"{name} was never agreed, so there is nothing to compare it with."
        raise PaperError(msg)
    try:
        old, new = copy.read_text().splitlines(), page.path.read_text().splitlines()
    except UnicodeDecodeError:
        return page_state(paper, page)
    return "\n".join(difflib.unified_diff(old, new, "agreed", "now", lineterm="", n=1)) or "no change"


# --- claims


def lines_with(source: str, words: str) -> list[str]:
    """The lines of a stored result that hold these words; words that run over a line end stand for the whole passage."""
    wanted = " ".join(words.split())
    lines = [line for line in source.splitlines() if wanted in " ".join(line.split())]
    return lines or ([wanted] if wanted in " ".join(source.split()) else [])


def evidence(claim: Claim) -> tuple[str, list[str]]:
    """(the stored row or rows the claim rests on, what is wrong with them)."""
    if not claim.source.is_file():
        return "", [f"its source {claim.source} is gone"]
    try:
        source = claim.source.read_text()
    except UnicodeDecodeError:
        return "", [f"its source {claim.source} is no text file: name the table or data file that shows it"]
    rows, problems = [], []
    for words in (claim.find, *claim.against):
        lines = lines_with(source, words)
        if not lines:
            problems.append(f"{claim.source.name} no longer holds “{words}”")
        elif len(lines) > 1:
            problems.append(f"“{words}” stands in {len(lines)} rows of {claim.source.name}: name the one")
        # a comma between two cells is no thousands separator
        rows += [line.replace(",", " | ") if claim.source.suffix == ".csv" else line for line in lines]
    return "\n".join(rows), problems


def claim_digest(claim: Claim, rows: str) -> str:
    return digest(claim.says, str(claim.source.name), claim.find, *claim.against, rows)


def holds(flat_text: str, words: str) -> bool:
    return wording.flat(words).lower() in flat_text.lower()


def lapses(paper: Paper, claim: Claim) -> list[str]:
    """Why the claim no longer stands: its row, its words, its numbers, or a change since a reader read it."""
    rows, problems = evidence(claim)
    if not holds(paper.flat_text, claim.says) and not claim.weak:  # a weak result that is not said has its own refusal
        problems.append(f"the paper no longer says “{claim.says}”")
    if rows and not problems:
        said = wording.flat(claim.says)
        names = {n.token for name in claim.names for n in wording.numbers(wording.flat(name))}
        wrong = [n.token for n in wording.numbers(said) if n.token not in names and not wording.shown_by(n, rows)]
        problems += [f"it says {t}, its row does not" for t in wrong]
    read = paper.state["claims"].get(claim.id)
    if read and not problems and read["digest"] != claim_digest(claim, rows):
        problems.append("its words or its row changed after a reader cleared it")
    return problems


def clear(paper: Paper, ids: list[str], report: Path) -> str:
    """Record that a fresh reader read these claims: the report has to quote the words of each."""
    if not report.is_file():
        msg = f"{report} is not there. A lapsed claim is cleared by a fresh reader's written report (references/readers.md)."
        raise PaperError(msg)
    by_id, said = {c.id: c for c in paper.claims}, wording.flat(report.read_text())
    for name in ids:
        if name not in by_id:
            msg = f"The register has no claim {name!r}."
            raise PaperError(msg)
        rows, problems = evidence(by_id[name])
        if problems:
            msg = f"{name} cannot be cleared: {'; '.join(problems)}. Mend its row in the register first."
            raise PaperError(msg)
        if not holds(said, by_id[name].says):
            msg = f"{report} does not quote “{by_id[name].says}”, so that reader has not read claim {name}. Give the sentence to a fresh reader."
            raise PaperError(msg)
        paper.state["claims"][name] = {"digest": claim_digest(by_id[name], rows), "report": str(report)}
    paper.save()
    return f"cleared by {report}: {', '.join(ids)}"


# --- the check, one function a rule


def check_patterns(paper: Paper, report: Report) -> None:
    """Words and patterns the author, or this paper, does not allow; an allowed phrase is taken out first."""
    text = paper.flat_text
    this_paper_allows = [a["phrase"] for a in paper.config.get("allow", [])]
    for rule in paper.refusals:
        pattern = rule.get("pattern") or rf"\b{re.escape(rule['phrase'])}\b"
        allowed = text
        for phrase in [*rule.get("allow", []), *this_paper_allows]:
            allowed = re.sub(re.escape(phrase), lambda m: " " * len(m[0]), allowed, flags=re.IGNORECASE)
        report.refused += [f"“{_around(text, m.start(), m.end())}”: {rule['why']}" for m in re.finditer(pattern, allowed, re.IGNORECASE)]
    for silent in paper.config.get("silent", []):
        spoken = [w for w in silent["words"] if re.search(rf"\b{re.escape(w)}\b", text, re.IGNORECASE)]
        report.refused += [f"“{w}” is not said in this paper: {silent['why']}" for w in spoken]
        if silent.get("allude") and not holds(text, silent["allude"]):
            report.listed.append(f"the sentence that alludes to it is missing: “{silent['allude']}”")
    report.refused += [f"placeholder “{_around(text, m.start(), m.end())}”" for m in PLACEHOLDER.finditer(text)]


def _around(text: str, start: int, end: int) -> str:
    margin = 40  # characters on either side, enough to find the place
    return text[max(0, start - margin) : end + margin].strip()


def check_claims(paper: Paper, report: Report) -> None:
    for claim in paper.claims:
        if claim.dropped:
            continue
        report.refused += [f"claim {claim.id} has lapsed: {why}" for why in lapses(paper, claim)]
    if unread := [c.id for c in paper.claims if not c.dropped and c.id not in paper.state["claims"]]:
        report.listed.append(f"{len(unread)} claim(s) that no reader has read yet: {', '.join(unread)}")


def check_weak(paper: Paper, report: Report) -> None:
    """A weak result is in the paper with its size, cause and remedy, or out of it on the author's own words."""
    ids = {c.id for c in paper.claims}
    for claim in (c for c in paper.claims if c.weak):
        if claim.dropped:
            if claim.narrows not in ids:
                report.refused.append(f"weak result {claim.id} was dropped, and `narrows` names no claim of the register that was narrowed with it")
            continue
        if missing := [name for name in ("size", "cause", "mend") if not getattr(claim, name)]:
            report.refused.append(f"weak result {claim.id} has no {', '.join(missing)}: argue it, or ask the author")
        if not holds(paper.flat_text, claim.says):
            report.refused.append(f"weak result {claim.id} is left out: the text does not say “{claim.says}”. Only the author's own words take it out")


def check_rows(paper: Paper, report: Report) -> None:
    """Every claim rests on a system and a model that the paper is about."""
    if "rows" not in paper.config:
        report.not_checked.append("systems and models: paper.toml names no `rows` file")
        return
    rows = read_toml(paper.path(paper.config["rows"]), f"Its form: {ASSETS / 'rows.example.toml'}.")
    for claim in paper.claims:
        source = next((s for s in rows.get("source", []) if fnmatch.fnmatch(str(claim.source), str(paper.path(s["path"])))), None)
        if source is None:
            report.refused.append(f"claim {claim.id}: {claim.source} is none of the paper's results. Add it to {paper.config['rows']} if the paper is about it")
            continue
        for column, names in (("system", rows["systems"]), ("model", rows["models"])):
            strangers = {v for v in _column(claim, source.get(column)) if v not in names}
            report.refused += [f"claim {claim.id} rests on the {column} {v}, which the paper is not about" for v in sorted(strangers)]


def _column(claim: Claim, column: str | None) -> list[str]:
    """What this column holds in the rows of a table of data that the claim names."""
    if column is None or not claim.source.is_file():
        return []
    lines = claim.source.read_text().splitlines()
    wanted = [line for words in (claim.find, *claim.against) for line in lines_with("\n".join(lines[1:]), words)]
    delimiter = "\t" if claim.source.suffix == ".tsv" else ","
    return [row[column] for row in csv.DictReader([lines[0], *wanted], delimiter=delimiter)]


def pdf_text(pdf: Path) -> str:
    if shutil.which("pdftotext") is None:
        msg = "pdftotext is not installed (package poppler-utils); the check of pages and names needs it."
        raise PaperError(msg)
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout


def body_pages(text: str) -> tuple[int, str]:
    """(pages of the body, its text): what stands before the references, which the page limits do not count."""
    heading = REFERENCES_HEADING.search(text)
    body = text[: heading.start()] if heading else text
    pages = body.split("\f")
    # a running head (it stands on the page before too) and the numbers of a draft's lines are no text of the last page
    head = {line.strip() for line in pages[-2].splitlines()} if len(pages) > 1 else set()
    last = [line for line in map(str.strip, pages[-1].splitlines()) if line and line not in head and not line.isdigit()]
    return len(pages) - (not last), body


def check_venue(paper: Paper, report: Report) -> None:
    pdf = paper.config.get("pdf")
    if not paper.venue or not pdf or not paper.path(pdf).is_file():
        missing = "`venue`" if not paper.venue else f"`pdf`, or {pdf} is not built" if pdf else "`pdf`"
        report.not_checked.append(f"pages, and names under blind review: paper.toml names no {missing}")
        return
    count, body = body_pages(pdf_text(paper.path(pdf)))
    limit, blind = paper.venue.get("pages", UNKNOWN), paper.venue.get("blind", UNKNOWN)
    if limit == UNKNOWN or blind == UNKNOWN:
        report.not_checked.append("the venue's page limit or anonymity is `unknown`: read its call for papers")
    if limit != UNKNOWN and count > limit:
        report.refused.append(f"{count} pages before the references, {paper.venue['name']} allows {limit}")
    if blind is True:
        flat_body = " ".join(body.split()).lower()
        named = [a for a in paper.config.get("authors", []) if a.lower() in flat_body]
        report.refused += [f"the author {a} is named, and {paper.venue['name']} reviews blind" for a in named]


def check_numbers(paper: Paper, report: Report) -> None:
    """Numbers in digits that no claim covers: listed for the claims reader, never refused. Of tables, whole rows."""
    tables = re.findall(r"^\|[^\n]*|\\begin\{tabular\}.*?\\end\{tabular\}", paper.text, re.MULTILINE | re.DOTALL)
    prose = paper.text
    for table in tables:
        prose = prose.replace(table, " ")
    said = [re.compile(re.escape(wording.flat(wording.without_addresses(c.says))), re.IGNORECASE) for c in paper.claims]
    text = _without(said, wording.flat(wording.without_addresses(prose)))
    loose = [n for n in wording.numbers(text) if not n.token.isalpha()]
    report.listed += [f"number without a claim: “{_around(text, n.start, n.end)}”" for n in loose]
    rows = [wording.flat(wording.without_addresses(row)) for table in tables for row in table.split("\\\\")]
    bare_rows = [row for row in (_without(said, r) for r in rows) if any(_is_result(c) for c in re.split(r"[|&]", row.strip("| "))[1:])]
    report.listed += [f"table row without a claim: “{row[:80]}”" for row in bare_rows]
    report.listed.append(f"in all {len(loose)} number(s) of the prose and {len(bare_rows)} row(s) of tables without a claim")


def _is_result(cell: str) -> bool:
    """A cell that holds numbers and little else."""
    return sum(c.isdigit() for c in cell) > sum(c.isalpha() for c in cell)


def _without(patterns: list[re.Pattern[str]], text: str) -> str:
    for pattern in patterns:
        text = pattern.sub(" ", text)
    return text


def check_made(paper: Paper, report: Report) -> None:
    """A table or figure older than its script or its data."""
    for made in paper.config.get("made", []):
        output, needs = paper.path(made["path"]), [made["script"], *made.get("data", [])]
        inputs = [Path(p) for n in needs for p in (glob.glob(str(paper.path(n))) or [str(paper.path(n))])]
        if gone := [str(p) for p in (output, *inputs) if not p.exists()]:
            report.listed.append(f"{made['path']}: not there: {', '.join(gone)}")
        elif newer := [p.name for p in inputs if p.stat().st_mtime > output.stat().st_mtime]:
            report.listed.append(f"{made['path']} is stale: newer than it: {', '.join(newer)}")


def check_beside(paper: Paper, report: Report) -> None:
    """What has to be said in every caption that names a rival."""
    captions = re.findall(r"\\caption(?:\[[^\]]*\])?\{((?:[^{}]|\{[^{}]*\})*)\}|^!\[(.*?)\]\(", paper.text, re.MULTILINE)
    for rule in paper.config.get("beside", []):
        for caption in (wording.flat(a or b) for a, b in captions):
            if re.search(rf"\b{re.escape(rule['rival'])}\b", caption, re.IGNORECASE) and not re.search(rule["say"], caption, re.IGNORECASE):
                report.listed.append(f"a caption names {rule['rival']} without {rule['what']}: “{caption[:80]}”")


CHECKS: tuple[Callable[[Paper, Report], None], ...] = (
    check_patterns, check_claims, check_weak, check_rows, check_venue, check_numbers, check_made, check_beside,
)  # fmt: skip


def check(paper: Paper) -> Report:
    report = Report()
    if paper.library is None:
        report.not_checked.append(f"the author's standing rules: no library is set up in {paper.settings_path}")
    for rule in CHECKS:
        rule(paper, report)
    return report


# --- what the other commands print


def grid(paper: Paper) -> list[str]:
    """Claims by message and kind of evidence, a hole written as a hole."""
    kinds = paper.config.get("kinds", [])
    lines = [" | ".join(["message", *kinds])]
    for message in paper.config.get("message", []):
        counts = [sum(c.message == message["id"] and c.kind == kind and not c.dropped for c in paper.claims) for kind in kinds]
        lines.append(" | ".join([f"{message['id']}. {message['says']}", *(str(n) if n else "HOLE" for n in counts)]))
    known = {m["id"] for m in paper.config.get("message", [])}
    lines += [f"claim {c.id}: no message {c.message} or no kind {c.kind!r} in paper.toml" for c in paper.claims if c.message not in known or c.kind not in kinds]
    return lines


def venue_line(paper: Paper) -> str:
    """Where the paper goes and whether its template is here, or that nobody has said."""
    if not paper.venue:
        return "VENUE: not chosen. Ask the author first: the template, the page limit and the deadlines follow from it"
    rules = [f"{name.replace('_', ' ')} {paper.venue.get(name, UNKNOWN)}" for name in ("pages", "blind", "abstract_due", "paper_due")]
    template = paper.config.get("template", "")
    here = f"template in {template}" if template and paper.path(template).is_dir() else f"NO TEMPLATE HERE: fetch {paper.venue.get('style', UNKNOWN)}, and set `template` to its folder"
    return f"VENUE: {paper.venue['name']}; {'; '.join(rules)}; {here}"


def writing_line(paper: Paper) -> str:
    """Whose writing the paper follows, or that it has the skill's default."""
    voice = paper.config.get("voice", "")
    if voice and paper.library and (count := len(library.prose_files(paper.library, voice))):
        return f"WRITING STYLE: {voice}, {count} papers and samples in the library"
    return "WRITING STYLE: the skill's default (references/plain_style.md). Ask the author for papers or snippets of their own, if nobody has"


def calendar(paper: Paper, today: date) -> list[str]:
    """What is still to be done, by day; a day that has passed says so."""
    left = sorted((d for d in paper.config.get("date", []) if not d.get("done")), key=lambda d: d["by"])
    return [f"  {d['by']}{' PASSED' if d['by'] < today else ''}: {d['what']}" for d in left] or ["  no dates: work back from the deadline"]


def opening(paper: Paper) -> list[str]:
    """The opening questions that have no answer in paper.toml."""
    asked = {"reader": "who is the reader", "limits": "what may not be said, and who has to approve the paper", "runs": "what can still be run", "edited_in": "in what is it edited, and by whom"}
    return [f"OPEN: {question}? (`{name}` in paper.toml)" for name, question in asked.items() if not paper.config.get(name)]


def status(paper: Paper) -> str:
    today = datetime.now().astimezone().date()
    lines = [paper.config.get("title", "(no title)"), "", venue_line(paper), writing_line(paper), *opening(paper), "", "DATES", *calendar(paper, today), "", "PAGES"]
    for page in paper.pages:
        kept = paper.state["pages"].get(page.name, {})
        words = f" ({kept['when']}: “{kept['words']}”)" if kept else ""
        lines.append(f"  {page.stage} {page.name}: {page_state(paper, page)}{words}")
        lines += [f"      condition {i}, open: {c['text']}" for i, c in enumerate(kept.get("conditions", []), 1) if not c["done"]]
    if paper.path(paper.config.get("claims", "claims.toml")).is_file():
        lapsed = [f"  {c.id}: {why}" for c in paper.claims if not c.dropped for why in lapses(paper, c)]
        lines += ["", f"CLAIMS: {len(paper.claims)}, lapsed: {len({x.split(':')[0] for x in lapsed})}", *lapsed]
        lines += ["", "MESSAGES BY KIND OF EVIDENCE (claims)", *(f"  {x}" for x in grid(paper))]
    else:
        lines += ["", "CLAIMS: no register yet (it begins at stage 2)"]
    if comments := paper.config.get("comments"):
        rows = read_toml(paper.path(comments), "It holds one [[comment]] a comment: who, says, answer.").get("comment", [])
        unanswered = [f"  {c['who']}: {c['says']}" for c in rows if not c.get("answer")]
        lines += ["", f"OPEN COMMENTS: {len(unanswered)}", *unanswered]
    return "\n".join(lines)


def skeleton(text: str) -> str:
    """Headings, and the first sentence of every paragraph; after a label in bold at its head ("Results."), the sentence that follows the label."""
    body = text.split("\\begin{document}", 1)[-1].split("\\end{document}")[0]
    body = re.sub(r"(?m)(?<!\\)%.*$|\\label\{[^{}]*\}", "", body)
    body = re.sub(r"\\begin\{(figure|table|tabular|thebibliography)\*?\}.*?\\end\{\1\*?\}", "\n\n", body, flags=re.DOTALL)
    body = re.sub(r"\s*\\begin\{(equation|align)\*?\}.*?\\end\{\1\*?\}", " ", body, flags=re.DOTALL)  # a sentence may go on after it
    body = re.sub(r"(?m)^(#+ .*|\\(?:sub)*section\*?\{.*?\})", r"\n\n\1\n\n", body)
    lines = []
    for paragraph in re.split(r"\n\s*\n", body):
        text_of_it = paragraph.strip()
        if heading := re.match(r"#+ (.*)|\\(?:sub)*section\*?\{(.*?)\}", text_of_it):
            lines += ["", (heading[1] or heading[2]).upper()]
        elif text_of_it and text_of_it[0] not in "|!<" and re.search(r"[a-z] [a-z]", re.sub(r"\\[a-zA-Z]+(?:\[[^\]]*\])?\{[^{}]*\}", "", text_of_it)):  # not commands alone
            label = re.match(r"(?:\\(?:textbf|paragraph)\{([^{}]*)\}|\*\*(.+?)\*\*)\s*", text_of_it)
            named = f"[{(label[1] or label[2]).rstrip('.')}] " if label else ""
            # an abbreviation, an initial or a decimal point does not end a sentence
            ends = r"(?<!\bet al)(?<!\be\.g)(?<!\bi\.e)(?<!\bcf)(?<!\bvs)(?<!\bFig)(?<!\bEq)(?<!\bSec)(?<![^\d\s]\s[A-Z])(?<!^[A-Z])[.?!](?=\s+[\\A-Z(“\"$])"
            sentence = wording.flat(text_of_it[label.end() :] if label else text_of_it)
            end = re.search(ends, sentence)
            lines.append(f"- {named}{sentence[: end.end()] if end else sentence}")
    return "\n".join(lines).strip()


def compare(paper: Paper | None, old: Path, new: Path, settings: Path, copied_run: int) -> tuple[wording.Comparison, list[str]]:
    """The comparison, and what it could not look at."""
    word_lists = read_toml(ASSETS / "word_lists.toml", "It comes with the skill.")
    author = paper.config.get("voice") if paper else None
    past = library.prose_files(library.load_settings(settings), author) if settings.is_file() else []
    not_checked = [] if past else ["copied runs of words: no past papers in a library"]
    texts = ((p.parent.name, p.read_text()) for p in past)
    return wording.compare(old.read_text(), new.read_text(), word_lists, texts, copied_run), not_checked


def plan_config(paper: Paper) -> str:
    """Settings for research-plan's builder, from the rules that stand in the library and in paper.toml. JSON is YAML."""
    outline = paper.config.get("outline", {})
    banned = {r["phrase"]: r.get("instead", r["why"]) for r in paper.refusals if "phrase" in r}
    checks = {**outline, **({"banned": banned} if banned else {})}
    path = paper.path(paper.config["text"]).parent / "plan.config.yaml"
    note = "# Written by paper.py plan-config from paper.toml and the author's rules: change those, not this file."
    if path.is_file() and not path.read_text().startswith(note):
        msg = f"{path} was written by hand. Move its settings into `[outline]` and `[[refuse]]` of paper.toml, then remove it."
        raise PaperError(msg)
    path.write_text(f"{note}\n{json.dumps({'plan-check': checks}, indent=2, ensure_ascii=False)}\n")
    return f"wrote {path}"


def refs(paper: Paper) -> tuple[str, bool]:
    if "bibliography" not in paper.config:
        msg = "paper.toml names no `bibliography`."
        raise PaperError(msg)
    found = bibliography.check(paper.path(paper.config["bibliography"]).read_text())
    lines = [f"{f.verdict.upper()} {f.key}: {f.why}" for f in found]
    counts = ", ".join(f"{v}: {sum(f.verdict == v for f in found)}" for v in bibliography.Verdict)
    return "\n".join([*lines, f"{len(found)} entries; {counts}"]), any(f.verdict == bibliography.Verdict.REFUSED for f in found)


def shown(refused: list[str], listed: list[str], not_checked: list[str]) -> str:
    lines = [*(f"REFUSED: {x}" for x in refused), *(f"to read: {x}" for x in listed), *(f"NOT CHECKED: {x}" for x in not_checked)]
    return "\n".join([*lines, f"{len(refused)} refused, {len(listed)} to read, {len(not_checked)} not checked"])


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    top.add_argument("--folder", type=Path, default=Path())
    top.add_argument("--settings", type=Path, default=library.DEFAULT_SETTINGS)
    commands = top.add_subparsers(dest="command", required=True)
    for name in ("status", "check", "plan-config"):
        commands.add_parser(name)
    p = commands.add_parser("agree")
    p.add_argument("page")
    p.add_argument("--words", required=True, help="the author's own words that are the yes")
    p.add_argument("--condition", action="append", default=[], help="what the yes asks for; may be given more than once")
    p = commands.add_parser("done")
    p.add_argument("page")
    p.add_argument("number", type=int)
    commands.add_parser("diff").add_argument("page")
    p = commands.add_parser("cleared")
    p.add_argument("claims", nargs="+")
    p.add_argument("--report", type=Path, required=True)
    commands.add_parser("refs").add_argument("--fetch", metavar="ID", help="print the entry of a DOI or an arXiv number")
    p = commands.add_parser("compare")
    p.add_argument("old", type=Path)
    p.add_argument("new", type=Path)
    p.add_argument("--copied-run", type=int, default=12, help="words in a row that count as copied from a past paper")
    commands.add_parser("skeleton").add_argument("file", type=Path, nargs="?")
    return top


def run(a: argparse.Namespace) -> tuple[str, bool]:
    """(what to print, whether something was refused)."""
    if a.command == "compare":
        paper = Paper(a.folder, a.settings) if (a.folder / "paper.toml").is_file() else None
        found, not_checked = compare(paper, a.old, a.new, a.settings, a.copied_run)
        return shown(found.refused, found.listed, not_checked), bool(found.refused)
    if a.command == "refs" and a.fetch:
        return bibliography.bibtex(a.fetch), False
    if a.command == "skeleton" and a.file:
        return skeleton(whole_text(a.file)), False
    paper = Paper(a.folder, a.settings)
    match a.command:
        case "check":
            found = check(paper)
            return shown(found.refused, found.listed, found.not_checked), bool(found.refused)
        case "refs":
            return refs(paper)
        case "status":
            return status(paper), False
        case "agree":
            return agree(paper, a.page, a.words, a.condition), False
        case "done":
            return condition_done(paper, a.page, a.number), False
        case "diff":
            return page_diff(paper, a.page), False
        case "cleared":
            return clear(paper, a.claims, a.report), False
        case "skeleton":
            return skeleton(paper.text), False
        case _:
            return plan_config(paper), False


def main(arguments: list[str] | None = None) -> int:
    try:
        text, refused = run(parser().parse_args(arguments))
    except (PaperError, library.LibraryError, OSError, ValueError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    print(text)
    return int(refused)


if __name__ == "__main__":
    sys.exit(main())
