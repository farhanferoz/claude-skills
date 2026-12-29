#!/usr/bin/env python3
"""Publish a results note as a GitHub issue, once it passes the checks and an independent reader has read it as GitHub shows it.

Steps, in order:

1. Drop the note's ``## Internal sources`` section. Refuse an internal code left above it, a project's banned terms
   (``--banned-terms FILE``), a reference a reader cannot follow to its source, and a link to a data file that the
   posted version does not have.
   Refuse maths that GitHub will not draw or a reader cannot follow (``note_check``): a command GitHub refuses, a symbol
   not explained in words before it is used, a long formula inside a sentence, two equations in one display.
   ``--notation NOTE.md``: the overview of a set, whose symbol tables hold for this note too.
2. Join hard wraps (``note_check.unwrap``) so GitHub shows each paragraph as one; refuse a local link to anything but an image.
3. Render the body with GitHub's Markdown renderer, refuse a code block, italics inside maths, or a ``$$`` left unrendered, and
   draw the page as GitHub shows it (``github_page``): ``page.html`` and ``page.pdf`` in ``--out``.
4. Refuse a heading that is a question, more tables than anybody reads, a table of symbols and "we" or "our" (``note_check.unread_form``, ``first_person``), but for what the
   posted version already has. Refuse a paragraph that gives several results with their errors and names no figure and no table
   (``refuse_results_in_text``; a paragraph posted that way may stay). Refuse a new note whose header line does not say where its results
   come from, a result in one that says "no results yet" (``refuse_results_before_there_are_any``), words such as "today's" that are false once
   the method changes (``refuse_passing_words``), and a page with fewer display formulas than
   the posted one, or than its first dry run, until each lost one has its reason (``refuse_dropped_formulas``). Name the sections nobody has read (new, or changed since the issue was posted or since the reader's report) and write
   ``reader_brief.md`` for them, unless a section gives its result in tables or text before any picture of it
   (``note_check.unpictured_results``; a section posted that way may stay), or a line agreed with the owner is not on the page
   (``agreed_list.py``, where it is installed): the page is drawn to look at, and nothing more. A new issue needs such a list. A dry run (the default) stops
   here; it uploads and posts nothing. Where the note's folder has ``exam/result.md``, it prints which page the reader's exam
   read, this page, and the sections changed since.
5. ``--publish``: refuse unless the reader's report (``--read FILE``) clears every one of those sections; then upload the figures
   (cached by content hash), create the issue or replace its body, and with ``--parent`` attach it as a sub-issue. A new issue
   is linked the same day from the project's story page: the pages of ``story_pages.toml`` are printed.

Usage::

    publish_issue.py NOTE.md --repo OWNER/NAME (--issue N | --title TITLE) [--labels a,b] [--parent N] [--out DIR] [--notation NOTE.md]
                     [--internal-pattern REGEX ...] [--banned-terms FILE] [--read REPORT] [--browser PATH] [--publish]
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import html.parser
import itertools
import json
import re
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path



def version_order(folder: Path) -> tuple[list[int], float]:
    """Sorts installed versions: by the numbers in the folder's name, then by age for names without any (a commit's)."""
    numbers = folder.name.split(".")
    return [int(n) for n in numbers] if all(n.isdecimal() for n in numbers) else [], folder.stat().st_mtime


def guards_lib(plugin: Path) -> Path:
    """The guards plugin's shared checks: beside `plugin` in a clone, or in its newest installed version.

    explainer-page's sibling_plugin.py does the same: a plugin cannot import the code that finds another plugin.
    """
    clone = plugin.parent / "guards" / "hooks" / "lib"
    installed = [v for v in (plugin.parent.parent / "guards").glob("*") if (v / "hooks" / "lib").is_dir()]
    if clone.is_dir() or not installed:
        return clone
    return max(installed, key=version_order) / "hooks" / "lib"


NOTE_CHECK_DIR = guards_lib(Path(__file__).resolve().parents[3])
try:
    sys.path.insert(0, str(NOTE_CHECK_DIR))
    import note_check
    import reader_report
except ImportError as missing:
    msg = f"note_check.py and reader_report.py not found in {NOTE_CHECK_DIR}: install the guards plugin from the same marketplace"
    raise SystemExit(msg) from missing
import github_page

FIGURE_RECORDS = Path.home() / ".claude" / "hooks" / "lib" / "figure_read.py"  # the owner's record of accepted pictures, where it is installed
AGREED_LIST = FIGURE_RECORDS.with_name("agreed_list.py")  # what was agreed with the owner for a note, where it is installed
STORY_PAGES = Path.home() / ".claude" / "config" / "story_pages.toml"  # "OWNER/NAME" = { <story> = "<address>" }, where there are any
DEFAULT_UPLOAD_CACHE = Path.home() / ".cache" / "results-note" / "uploads.json"
# Facts of our note format (not run settings): the heading that opens a note's
# internal trail, and the shapes of the codes that must stay below it.
INTERNAL_HEADING_RE = re.compile(r"^## Internal sources[ \t]*$", re.MULTILINE)
INTERNAL_CODE_RES: dict[str, re.Pattern[str]] = {
    # An absolute path on this machine or a cluster; "figures/x.png" is relative.
    "absolute path": re.compile(r"(?<![\w./~-])(?:/home/|/mnt/|/scratch/|/projects/|/lus/|~/)"),
    # A decision code such as D519; "3D" and "D-day" are not.
    "decision code": re.compile(r"\bD\d{2,4}\b"),
    # A Slurm job number: exactly seven digits standing alone. Not inside a longer number or a decimal (a comma-grouped
    # figure such as 1,000,000 has no seven-digit run), and not part of an identifier: after a letter, '/', ':', '=' or '-'
    # (arXiv:physics/0605197, a URL's ...?id=6615698) or before a letter (a DOI's 0015198X).
    "job number": re.compile(r"(?<![\w./:=-])\d{7}(?![\w])(?!\.\d)"),
}
# Fact: the endpoint GitHub's web editor uses for issue attachments. It is undocumented; the same call worked for
# PNG figures on 2026-10-09. content_type is the image's MIME type.
UPLOAD_URL = "https://uploads.github.com/user-attachments/assets?name={name}&content_type={content_type}&repository_id={repo_id}"
# Fact: the MIME types of the image formats an upload is made for; any other extension is refused.
IMAGE_CONTENT_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif"}
# Facts of the Markdown syntax this script reads.
IMAGE_LINK_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)((?:\s+\"[^\"]*\")?)\)")
PLAIN_LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
# Facts of Markdown and of the web: a references heading, a list item, and the pages that are never the cited work
# itself (a site's front page, a person's or a group's page).
REFERENCES_HEADING_RE = re.compile(r"^(?:#{1,6}\s*\**|\*\*)\s*references\b", re.IGNORECASE)
HEADING_RE = re.compile(r"^(?:#{1,6}\s|\*\*[^*]+\*\*[.:]?\s*$)")  # a Markdown heading, or a bold label alone on its line
LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
URL_RE = re.compile(r"https?://([^/\s)>]+)(/[^\s)>]*)?")
PERSONAL_PAGE_RE = re.compile(r"^/(?:~[^/]+|(?:people|faculty|staff|person|members?|homepage)(?:/[^/.]+)?)/?$", re.IGNORECASE)
HOMEPAGE_WORD_RE = re.compile(r"\bhome ?page\b", re.IGNORECASE)
INLINE_MATH_CLASS = "js-inline-math"
DISPLAY_MATH_CLASS = "js-display-math"
PLACEHOLDER_URL = "https://example.invalid/uploaded/{name}"
DATA_FILE_TYPES = {".csv", ".tsv", ".json", ".npz", ".parquet", ".xlsx"}  # files of numbers, which no reader of a note opens
MIN_VALUES = 3  # results with their error in one paragraph from which it has to name a figure or a table
# A state that passes: it is false from the next version or the next run on, and nothing on the page says so.
PASSING_WORD_RE = re.compile(r"\b(?:today|currently|at the moment(?! of)|right now|(?:is|are) (?:still )?running(?! (?:out|total|mean|average)))\b", re.IGNORECASE)
QUOTED_RE = re.compile(r"\"[^\"\n]*\"|“[^”\n]*”|^[ \t]*>.*$", re.MULTILINE)  # somebody's own words
VALUE_WITH_ERROR_RE = re.compile(r"\d[%)$]*\s*\(?(?:±|\\pm(?![A-Za-z]))\s*\$?\d")  # "a ± b", as words or as maths
SHOWN_BY_RE = re.compile(r"\b(?:figures?|fig\.|tables?)\s+\d", re.IGNORECASE)  # a paragraph that names what shows its results
SUMMARY_SECTION_RE = re.compile(r"^#{1,2}\s+(?:\d+[.)]\s*)?(?:question|answer|limits|references)\b", re.IGNORECASE)  # headings whose text sums up or cites
RESULTS_FROM_RE = re.compile(r"\bno results yet\b|\bresults (?:from|of)\b", re.IGNORECASE)  # what a new note says of its results above its first heading
NO_RESULTS_RE = re.compile(r"\bno results yet\b", re.IGNORECASE)
RESULT_HEADING_RE = re.compile(r"^#{2,6}\s.*\b(?:results?|tests|(?<!to be )tested|benchmarks?|conclusions?)\b", re.IGNORECASE)  # "Test problems" and "Still to be tested" report nothing
DATA_CITED_RE = re.compile(r"^#{1,6}\s+(?:references|links)\b", re.IGNORECASE)  # sections that may link the data of others
CORRECTED = 0.6  # share of words in common from which a paragraph is a posted one, corrected
FORMULAS_GONE = "formulas_gone.md"  # in the output folder: each display formula that a shorter page lost, and why
FORMULA_GONE_RE = re.compile(r"^- (\$\$.+?\$\$) =>[ \t]*(.*)$", re.MULTILINE)
TABLE_ROW_RE = re.compile(r"^[ \t>]*\|.*$", re.MULTILINE)
# The reader's exam of a note about a method: the author's record of it, and the line that names the page it read.
EXAM_RESULT = Path("exam") / "result.md"  # beside the note
EXAM_PAGE_RE = re.compile(r"^page ([0-9a-f]{12})\b", re.MULTILINE)
DRAWN_PAGES = "drawn_pages.json"  # beside the upload cache: the sections of every page drawn, by the page file's mark
# The reader's brief, and where its lists go.
PARAGRAPH_START = 110  # characters of a changed paragraph in the reader's brief: enough to find it on the page
READER_BRIEF = Path(__file__).resolve().parents[1] / "references" / "reader_brief.md"
SECTION_RE = re.compile(r"^## ", re.MULTILINE)


@dataclass(frozen=True)
class RenderCounts:
    """Formulas GitHub rendered as maths."""

    inline: int
    display: int


class NoteRefusedError(ValueError):
    """The note cannot be published as written; the message names what to change."""


def shareable_text(note_text: str) -> str:
    """The note above its ``## Internal sources`` heading; whole if it has none."""
    heading = INTERNAL_HEADING_RE.search(note_text)
    return note_text if heading is None else note_text[: heading.start()]


def refuse_internal_codes(text: str, patterns: dict[str, re.Pattern[str]] = INTERNAL_CODE_RES) -> None:
    """Raise ``ValueError`` listing each internal code in shareable ``text``.

    Line numbers are those of the note, since the text is the note's prefix.
    """
    hits = [
        f"line {number}: {kind} {match.group(0)!r}"
        for number, line in enumerate(text.splitlines(), start=1)
        for kind, pattern in patterns.items()
        for match in pattern.finditer(line)
    ]
    if hits:
        msg = "internal codes in the shareable text; for each, move it under ## Internal sources:\n  " + "\n  ".join(hits)
        raise ValueError(msg)


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def refuse_maths(text: str, notation: str = "") -> None:
    """Raise ``NoteRefusedError`` for maths that GitHub will not draw or a reader cannot follow; ``notation``: the text of the set's overview."""
    found = note_check.undrawable_maths(text) + note_check.unreadable_maths(text, shared=notation)
    if found:
        raise NoteRefusedError("maths to fix before anyone reads it:\n" + note_check.summarise(found))


@dataclass(frozen=True)
class BannedTerm:
    """A project's banned word or phrase and the word to write instead."""

    pattern: re.Pattern[str]
    replacement: str


def load_banned_terms(path: Path) -> list[BannedTerm]:
    """The terms in ``path``: one ``REGEX => replacement`` per line; blank lines and lines starting with ``#`` are skipped.

    Matching ignores case. Raises ``ValueError`` naming a line without ``=>``.
    """
    terms = []
    for number, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if "=>" not in line:
            msg = f"{path}:{number}: write each banned term as 'REGEX => replacement'"
            raise ValueError(msg)
        pattern, replacement = (part.strip() for part in line.split("=>", 1))
        terms.append(BannedTerm(re.compile(pattern, re.IGNORECASE), replacement))
    return terms


def _prose(text: str) -> str:
    """``text`` with code, maths and link targets blanked, offsets kept: what a reader reads as words."""
    masked = list(note_check.masked_code(text))
    for formula in note_check.formulas(text):
        masked[formula.start : formula.end] = " " * (formula.end - formula.start)
    prose = "".join(masked)
    return re.sub(r"\]\([^)]*\)", note_check.blank, URL_RE.sub(note_check.blank, prose))


def refuse_banned_terms(text: str, terms: list[BannedTerm]) -> None:
    """Raise ``NoteRefusedError`` listing each banned term in the prose of ``text`` (not in code, maths or URLs)."""
    prose = _prose(text)
    hits = [
        f"line {_line_of(text, m.start())}: {m.group(0)!r} -> write {term.replacement!r}"
        for term in terms
        for m in term.pattern.finditer(prose)
    ]
    if hits:
        raise NoteRefusedError("banned terms of this project:\n  " + "\n  ".join(sorted(hits, key=lambda h: int(h.split()[1][:-1]))))


def refuse_indirect_references(text: str) -> None:
    """Raise ``NoteRefusedError`` for a reference without a link, a link to a front page or a person's page, and "homepage".

    A reader should reach the cited paper, dataset or page in one click: a reference list item (under a References
    heading) must hold a link, and no link may point at a site's front page or at a person's or group's page.
    """
    hits = []
    in_references = False
    for number, line in enumerate(note_check.masked_code(text).split("\n"), start=1):
        if HEADING_RE.match(line):
            in_references = bool(REFERENCES_HEADING_RE.match(line))
        elif in_references and LIST_ITEM_RE.match(line) and not URL_RE.search(line):
            hits.append(f"line {number}: a reference with no link; link the paper itself (DOI, arXiv or publisher page)")
        for url in URL_RE.finditer(line):
            path = url.group(2) or "/"
            if path == "/" or PERSONAL_PAGE_RE.match(path):
                hits.append(f"line {number}: {url.group(0)!r} is a front page or a person's page; link the paper, dataset or page itself")
    prose = _prose(text)
    hits += [f"line {_line_of(text, m.start())}: 'homepage'; name and link the page itself" for m in HOMEPAGE_WORD_RE.finditer(prose)]
    if hits:
        raise NoteRefusedError("links a reader cannot follow to the source:\n  " + "\n  ".join(hits))


def internal_patterns(extra: list[str] | None) -> dict[str, re.Pattern[str]]:
    """The shared internal-code patterns plus a project's own (``--internal-pattern``), which add to them."""
    return {**INTERNAL_CODE_RES, **{f"pattern {p!r}": re.compile(p) for p in extra or []}}


def _gh(*args: str) -> str:
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=True).stdout


def upload(path: Path, repo_id: str, cache: dict[str, str], cache_path: Path = DEFAULT_UPLOAD_CACHE) -> str:
    """The figure's GitHub URL, uploading only bytes not uploaded before."""
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest not in cache:
        token = _gh("auth", "token").strip()
        out = subprocess.run(
            [
                *("curl", "-sS", "-X", "POST"),
                *("-H", f"Authorization: Bearer {token}"),
                *("-H", f"Content-Type: {IMAGE_CONTENT_TYPES[path.suffix.lower()]}"),
                *("--data-binary", f"@{path}"),
                UPLOAD_URL.format(name=path.name, content_type=IMAGE_CONTENT_TYPES[path.suffix.lower()], repo_id=repo_id),
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        cache[digest] = json.loads(out)["url"]
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, indent=1))
    return cache[digest]


def refuse_unaccepted_pictures(pictures: list[Path], cache: dict[str, str], records: Path = FIGURE_RECORDS) -> None:
    """Refuses a note with a new picture that its owner has not accepted; one uploaded before, or a machine without the record, passes.

    On 22 December 2026 three notes were posted with 14 pictures that no fresh reader had passed and the owner had never seen.

    Raises:
        NoteRefusedError: naming each picture and what to do.
    """
    new = [path for path in pictures if hashlib.sha256(path.read_bytes()).hexdigest() not in cache]
    if not new or not records.is_file():
        return
    asked = subprocess.run([sys.executable, str(records), "postable", *map(str, new)], capture_output=True, text=True, check=False)
    if asked.returncode:
        raise NoteRefusedError((asked.stdout or asked.stderr).strip())


def refuse_unfinished(note: Path, posted: Path, *, new: bool, agreed: Path = AGREED_LIST) -> None:
    """Refuses a note with a result that has no picture, one that lacks something agreed with its owner, and a new one without a list of that.

    ``posted``: the file with the version its readers have, empty for a new note. A machine without the list's check looks for the pictures only.
    On 22 December 2026 a page was handed over as ready without the figures its owner had asked for, and then with four results in tables only.

    Raises:
        NoteRefusedError: with the open lines and what to do.
    """
    if not agreed.is_file():
        if found := note_check.unpictured_results(str(note), shareable_text(note.read_text()), posted.read_text()):
            raise NoteRefusedError("open each of these sections with a figure of its result, and move its full table to the end:\n" + note_check.summarise(found))
        return
    asked = subprocess.run([sys.executable, str(agreed), "check", str(note), "--posted", str(posted), *(["--new"] if new else [])], capture_output=True, text=True, check=False)
    if asked.returncode:
        raise NoteRefusedError((asked.stdout or asked.stderr).strip())


def refuse_unread_form(text: str, posted: str) -> None:
    """Refuses a form that readers turn away from (``note_check.unread_form``); what the ``posted`` version already has may stay.

    Raises:
        NoteRefusedError: naming each heading and table, and what to write instead.
    """
    if found := note_check.unread_form(text, posted) + note_check.first_person(text, posted):
        raise NoteRefusedError("a form that nobody reads:\n" + note_check.summarise(found))


def data_links(text: str, posted: str = "") -> list[str]:
    """The targets of the links to data files that ``text`` has and the ``posted`` version does not, outside code and the references, which may cite data of others."""

    def linked(note: str) -> list[str]:
        cited = [part for part in section_texts(note_check.masked_code(note)).values() if not DATA_CITED_RE.match(part)]
        targets = [m.group(2) for part in cited for m in PLAIN_LINK_RE.finditer(part)]
        return [t for t in targets if Path(re.split(r"[?#]", t)[0]).suffix.lower() in DATA_FILE_TYPES]

    return [target for target in linked(text) if target not in set(linked(posted))]


def refuse_data_links(text: str, posted: str = "") -> None:
    """Refuses a link to a data file, but for those the ``posted`` version already has.

    Raises:
        NoteRefusedError: naming each link and what to do.
    """
    if found := data_links(text, posted):
        raise NoteRefusedError("links to data files, which a reader does not open; put each result on a figure, in a table or in a sentence, and drop the link:\n  " + "\n  ".join(found))


def is_correction(part: str, posted: set[str], value: re.Pattern[str] = VALUE_WITH_ERROR_RE) -> bool:
    """Whether ``part`` is one of the ``posted`` paragraphs, word for word or corrected, with no more results than it had."""
    if part in posted:
        return True
    words, results = part.split(), len(value.findall(part))
    return any(len(value.findall(old)) >= results and difflib.SequenceMatcher(None, words, old.split(), autojunk=False).ratio() >= CORRECTED for old in posted)


def refuse_passing_words(text: str, posted: str = "") -> None:
    """Refuses "today's method" and "these fits are running", outside quotations and references; a paragraph of the ``posted`` version may stay, also corrected.

    Raises:
        NoteRefusedError: naming each word with what stands around it.
    """

    def own(note: str) -> list[str]:
        judged = [section for section in section_texts(note).values() if not DATA_CITED_RE.match(section)]
        return [part for section in judged for part in paragraphs(QUOTED_RE.sub(note_check.blank, _prose(section)))]

    before = set(own(posted))
    found = [f"{part[max(0, m.start() - 40) : m.end() + 40]!r}" for part in own(text) if not is_correction(part, before, PASSING_WORD_RE) for m in PASSING_WORD_RE.finditer(part)]
    if found:
        raise NoteRefusedError("words that are false once the method changes; write in their place its version ('version 1.0') or the date ('on 29 December 2026', 'not finished on 29 December'); a quotation in \"quotation marks\" may stay:\n  " + "\n  ".join(found))


def results_in_text(text: str, posted: str = "", min_values: int = MIN_VALUES, value: re.Pattern[str] = VALUE_WITH_ERROR_RE) -> list[str]:
    """The paragraphs of ``text`` with ``min_values`` or more results (``value``) that name no figure and no table.

    Left out: the first page (above the first ``##`` heading, where the question and the answer stand), sections that sum up or cite, tables,
    display formulas, code, and a paragraph that the ``posted`` version has, corrected ones included (``is_correction``).
    """

    def judged(note: str) -> list[str]:
        plain = TABLE_ROW_RE.sub("", note_check.DISPLAY_MATH_RE.sub(note_check.blank, note_check.masked_code(note)))
        texts = list(section_texts(plain).values())
        if len(texts) > 1 and not SECTION_RE.match(texts[0]):
            texts = texts[1:]
        return [part for section in texts if not SUMMARY_SECTION_RE.match(section) for part in paragraphs(section)]

    before = set(judged(posted))
    return [part for part in judged(text) if len(value.findall(part)) >= min_values and not SHOWN_BY_RE.search(part) and not is_correction(part, before, value)]


def refuse_results_in_text(text: str, posted: str = "", min_values: int = MIN_VALUES) -> None:
    """Refuses a paragraph that tells results in text alone (``results_in_text``).

    Raises:
        NoteRefusedError: with the first words of each paragraph and what to do.
    """
    if found := results_in_text(text, posted, min_values):
        listed = "\n  ".join(part[:PARAGRAPH_START] for part in found)
        raise NoteRefusedError("results told in text alone; show them on a figure or in a table, and name it in the paragraph:\n  " + listed)


def first_page(text: str) -> str:
    """What stands above the first ``##`` heading."""
    return SECTION_RE.split(note_check.masked_code(text), maxsplit=1)[0]


def refuse_results_before_there_are_any(text: str, posted: str = "") -> None:
    """Refuses a new note that does not say where its results come from, and results in a note that says it has none yet.

    On 29 December 2026 a note that was wanted to understand a model gave ten pages of tests, although the model had not been trained.
    What the ``posted`` version has may stay. A worked example may state its uncertainty: tables, and fewer than ``MIN_VALUES`` results in a paragraph, pass.

    Raises:
        NoteRefusedError: with what the header line has to say, or each result and where it goes.
    """
    top = first_page(text)
    if not posted and not RESULTS_FROM_RE.search(top):
        raise NoteRefusedError("the header line does not say where the results come from: write 'results from <which trained runs, papers or calculation>', or 'no results yet' where the model is not trained or the note scopes a question")
    if not NO_RESULTS_RE.search(top):
        return
    before = set(paragraphs(posted))
    plain = TABLE_ROW_RE.sub("", note_check.masked_code(text))
    parts = [part for section in section_texts(plain).values() if not REFERENCES_HEADING_RE.match(section) for part in paragraphs(section)]
    if found := [part for part in parts if (RESULT_HEADING_RE.match(part) or len(VALUE_WITH_ERROR_RE.findall(part)) >= MIN_VALUES) and not is_correction(part, before)]:
        listed = "\n  ".join(part[:PARAGRAPH_START] for part in found)
        raise NoteRefusedError("this note says 'no results yet' and gives results; it explains the model alone, so take them out and keep them for the note on the trained model:\n  " + listed)


def formulas_gone(text: str, earlier: str) -> list[str]:
    """The display formulas of ``earlier`` that ``text`` has nowhere, not inside a sentence either; none unless ``text`` has fewer than ``earlier``."""

    def displayed(note: str) -> list[str]:
        return [m.group(1) for m in note_check.DISPLAY_MATH_RE.finditer(note_check.masked_code(note))]

    then = displayed(earlier)
    if len(displayed(text)) >= len(then):
        return []
    page = "".join(text.split())
    return [f"$$ {' '.join(formula.split())} $$" for formula in then if "".join(formula.split()) not in page]


def refuse_dropped_formulas(text: str, earlier: str, record: Path) -> None:
    """Refuses a page that got shorter by its formulas, until ``record`` has a reason for each one that is gone.

    Of 18 posted notes eight had lost formulas when they were corrected, the loss of a model among them (29 December 2026).

    Raises:
        NoteRefusedError: with the formulas that have no reason, after writing them to ``record``.
    """
    known = dict(FORMULA_GONE_RE.findall(record.read_text())) if record.exists() else {}
    gone = formulas_gone(text, earlier)
    if missing := [formula for formula in gone if not known.get(formula, "").strip()]:
        with record.open("a") as out:
            out.writelines(f"- {formula} => \n" for formula in missing if formula not in known)
        listed = "\n  ".join(missing)
        raise NoteRefusedError(f"formulas that the earlier page had are gone; a cut takes prose, never maths. Put each one back, or write in {record}, after its =>, what replaces it or why it was wrong:\n  {listed}")


def story_pages(repo: str, pages: Path = STORY_PAGES) -> dict[str, str]:
    """The pages that tell the project's story, by name; none where nobody listed them."""
    return tomllib.loads(pages.read_text()).get(repo, {}) if pages.is_file() else {}


def story_reminders(pages: dict[str, str], issue: int | None) -> list[str]:
    """What is left to do on the story's pages: a new note (no ``issue`` yet) is linked there, an updated one may have an old copy there."""
    if issue is None:
        return [f"link it today at its step of the story, if it belongs to {story}: {address}" for story, address in pages.items()]
    return [f"look for an old copy of issue {issue} under {story} ({address}): fetch the pages, run {Path(__file__).with_name('notion_copies.py')}; replace a copy by a link" for story, address in pages.items()]


def _is_local(target: str) -> bool:
    return "://" not in target and not target.startswith(("#", "mailto:"))


def _local_images(text: str, base_dir: Path) -> list[Path]:
    """The local pictures a text shows, outside code."""
    return [(base_dir / m.group(2)).resolve() for m in IMAGE_LINK_RE.finditer(note_check.masked_code(text)) if _is_local(m.group(2))]


def rewrite_images(text: str, base_dir: Path, uploader: Callable[[Path], str]) -> str:
    """``text`` with each local image link replaced by ``uploader(path)``; refuse any other local link.

    Fenced code and code spans are left alone. Raises ``NoteRefusedError`` for a missing image, an image format with
    no upload type, and a link to a local file that is no image (which must be committed and linked at a pinned commit).
    """
    problems: list[str] = []

    def image(match: re.Match[str]) -> str:
        alt, target, title = match.groups()
        if not _is_local(target):
            return match.group(0)
        path = (base_dir / target).resolve()
        if path.suffix.lower() not in IMAGE_CONTENT_TYPES:
            problems.append(f"image {target!r}: format not uploadable; convert it to PNG")
        elif not path.is_file():
            problems.append(f"image {target!r}: file not found beside the note")
        else:
            return f"![{alt}]({uploader(path)}{title})"
        return match.group(0)

    def plain(match: re.Match[str]) -> str:
        target = match.group(2)
        if _is_local(target):
            problems.append(f"link {target!r}: a local file that is not an image; commit it and link it at a pinned commit")
        return match.group(0)

    fenced = False
    out: list[str] = []
    for line in text.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            out.append(line)
            continue
        if fenced:
            out.append(line)
            continue
        parts = note_check.CODE_SPAN_RE.split(line)
        for i in range(0, len(parts), 2):
            parts[i] = PLAIN_LINK_RE.sub(plain, IMAGE_LINK_RE.sub(image, parts[i]))
        out.append("".join(parts))
    if problems:
        msg = "local links that cannot be published:\n  " + "\n  ".join(problems)
        raise NoteRefusedError(msg)
    return "\n".join(out)


class _RenderAudit(html.parser.HTMLParser):
    """Walks GitHub's rendered HTML counting formulas and collecting what must be refused."""

    def __init__(self) -> None:
        super().__init__()
        self.inline = 0
        self.display = 0
        self.problems: list[str] = []
        self._math_depth = 0
        self._code_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        classes = dict(attrs).get("class") or ""
        if tag == "math-renderer":
            self._math_depth += 1
            self.inline += INLINE_MATH_CLASS in classes.split()
            self.display += DISPLAY_MATH_CLASS in classes.split()
        elif tag == "pre":
            self.problems.append("a code block (<pre>) in the render; write it as text, or maths between $$ lines")
        elif tag == "em" and self._math_depth:
            self.problems.append("italics inside maths: a bare underscore or asterisk pair was read as emphasis; put the maths on its own $$ lines")
        elif tag == "code":
            self._code_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "math-renderer":
            self._math_depth -= 1
        elif tag == "code":
            self._code_depth -= 1

    def handle_data(self, data: str) -> None:
        if "$$" in data and not self._math_depth and not self._code_depth:
            snippet = data.strip().replace("\n", " ")[:60]
            self.problems.append(f"a literal $$ left outside maths ({snippet!r}): a display block needs a blank line before and after it")


def check_render(rendered: str) -> RenderCounts:
    """Formula counts of GitHub's ``rendered`` HTML; raise ``NoteRefusedError`` on a code block, italics in maths or a leftover ``$$``."""
    audit = _RenderAudit()
    audit.feed(rendered)
    audit.close()
    if audit.problems:
        msg = "the render check refused the body:\n  " + "\n  ".join(dict.fromkeys(audit.problems))
        raise NoteRefusedError(msg)
    return RenderCounts(audit.inline, audit.display)


def render_markdown(body: str, repo: str) -> str:
    """GitHub's own rendering of ``body`` (gfm mode, in the context of ``repo``).

    The request goes on standard input: one command-line argument over 128 KiB is refused by the kernel (measured
    2026-12-07: 120,000 bytes passed, 140,000 failed with "Argument list too long").
    """
    request = json.dumps({"text": body, "mode": "gfm", "context": repo})
    return subprocess.run(["gh", "api", "markdown", "--input", "-"], input=request, capture_output=True, text=True, check=True).stdout


def check_text(text: str, patterns: dict[str, re.Pattern[str]], terms: list[BannedTerm], notation: str = "") -> None:
    """Every refusal that reads the shareable ``text`` itself, before anything is uploaded or rendered."""
    try:
        refuse_internal_codes(text, patterns)
    except ValueError as refusal:
        raise NoteRefusedError(str(refusal)) from refusal
    refuse_maths(text, notation)
    refuse_banned_terms(text, terms)
    refuse_indirect_references(text)


def build_body(
    note_text: str,
    base_dir: Path,
    patterns: dict[str, re.Pattern[str]],
    uploader: Callable[[Path], str],
    terms: list[BannedTerm] | None = None,
    notation: str = "",
) -> str:
    """The issue body: shareable text that passes ``check_text``, hard wraps joined, local images uploaded."""
    text = shareable_text(note_text)
    check_text(text, patterns, terms or [], notation)
    return rewrite_images(note_check.unwrap(text), base_dir, uploader).rstrip() + "\n"


def section_texts(body: str) -> dict[str, str]:
    """The text of each section of a body by its fingerprint: the hash of its words, so a figure's address and a line break change nothing. The part above the first heading counts as one."""
    cuts = [0, *(m.start() for m in SECTION_RE.finditer(note_check.masked_code(body))), len(body)]
    found = {}
    for start, end in itertools.pairwise(cuts):
        text = body[start:end].strip()
        if text:
            words = " ".join(IMAGE_LINK_RE.sub(r"![\1]", text).split())
            found[hashlib.sha256(words.encode()).hexdigest()[:12]] = text
    return found


def sections(body: str) -> dict[str, str]:
    """The first line of each section of a body by its fingerprint (`section_texts`)."""
    return {mark: text.splitlines()[0].lstrip("# ") for mark, text in section_texts(body).items()}


def paragraphs(text: str) -> list[str]:
    """The paragraphs, tables and display formulas of a text, each as one line of words; a figure's address is left out."""
    return [" ".join(IMAGE_LINK_RE.sub(r"![\1]", part).split()) for part in re.split(r"\n\s*\n", text) if part.strip()]


def changed_paragraphs(text: str, posted: str) -> list[str]:
    """The paragraphs of a section that the ``posted`` issue does not have word for word; none when it shares no paragraph with it: the whole section is new."""
    before = set(paragraphs(posted))
    found = paragraphs(text)
    changed = [part for part in found if part not in before]
    return changed if len(changed) < len(found) else []


def unread(body: str, posted: str, report: str) -> dict[str, str]:
    """The sections of ``body`` that a reader must still read: neither posted word for word nor named in the reader's ``report``."""
    cleared = set(re.findall(r"^(?:read|fixed as:?) ([0-9a-f]{12})\b", report, re.MULTILINE))
    return {mark: heading for mark, heading in sections(body).items() if mark not in sections(posted) and mark not in cleared}


def refuse_unread(body: str, posted: str, report: str, asked: str = "") -> None:
    """Raise ``NoteRefusedError`` unless the reader's ``report`` covers every section that is new since ``posted`` and leaves no point open; ``asked`` is the body as the reader got it."""
    left = unread(body, posted, report)
    problems = [f"not read: {mark} {heading!r}" for mark, heading in left.items()]
    if report or left:
        problems += reader_report.point_problems(report, body, asked)
    if problems:
        msg = "an independent reader has to clear the page first: send reader_brief.md to a fresh agent, fix what it finds, and pass its report with --read:\n  "
        raise NoteRefusedError(msg + "\n  ".join(problems))


def section_lengths(body: str) -> dict[str, int]:
    """The number of words of each section of a body, tables and formulas included, by its heading."""
    return {text.splitlines()[0].lstrip("# "): len(text.split()) for text in section_texts(body).values()}


def growth(first: dict[str, int], now: dict[str, int]) -> str:
    """One line: the words of a note at its first dry run and now, and what each section gained or lost, the largest gain first."""
    changes = {name: now.get(name, 0) - first.get(name, 0) for name in {**first, **now}}
    listed = ", ".join(f"{name!r} {change:+d}" for name, change in sorted(changes.items(), key=lambda item: -item[1]) if change)
    return f"{sum(first.values())} words at the first dry run, {sum(now.values())} now" + (f": {listed}" if listed else "")


def write_brief(out_dir: Path, pdf: Path, left: dict[str, str], body: str, posted: str) -> None:
    """Write the reader's brief for the sections ``left`` of ``body`` beside the page; of a section the ``posted`` issue has in part, only the changed paragraphs."""
    brief = READER_BRIEF.read_text().split("\n---\n", 1)[1].strip()
    texts = section_texts(body)
    lines = []
    for mark, heading in left.items():
        changed = changed_paragraphs(texts[mark], posted)
        lines += [f"- {mark} {heading}" + (": judge ONLY these changed paragraphs, given by their first words" if changed else "")]
        lines += [f"  - {part[:PARAGRAPH_START]}" for part in changed]
    listed = "\n".join(lines)
    (out_dir / "reader_brief.md").write_text(brief.replace("<PAGE>", str(pdf)).replace("<SECTIONS>", listed).replace("<REPORT>", str(out_dir / "reader_report.md")) + "\n")


def exam_report(exam: Path, drawn: dict[str, dict[str, str]], mark: str, now: dict[str, str]) -> str:
    """One line on the reader's exam recorded in ``exam``: the page it read, this page (``mark``), and the sections changed since.

    ``drawn``: the sections of every page drawn so far by its mark; ``now``: the sections of this page.
    """
    read = EXAM_PAGE_RE.search(exam.read_text())
    if read is None:
        return f"{exam} names no page; copy into it the line 'page <mark>' that starts the exam reader's report"
    line = f"the exam read page {read.group(1)}, this page is {mark}"
    if (then := drawn.get(read.group(1))) is None:
        return f"{line}; the exam's page is not one drawn here, so its changed sections cannot be named"
    changed = [heading for key, heading in now.items() if key not in then]
    gone = [heading for key, heading in then.items() if key not in now and heading not in changed]
    listed = [f"changed since: {', '.join(map(repr, changed))}"] if changed else []
    listed += [f"gone since: {', '.join(map(repr, gone))}"] if gone else []
    return f"{line}; " + ("; ".join(listed) or "the words of every section are the same")


def post_issue(repo: str, body_file: Path, *, issue: int | None, title: str | None, labels: list[str]) -> dict[str, object]:
    """Create the issue (``title``) or replace the body of ``issue``; return the API's issue object.

    Uses the REST API directly: ``gh issue edit`` fails on the retired Projects classic API.
    """
    label_args = [arg for label in labels for arg in ("-f", f"labels[]={label}")]
    if issue is None:
        out = _gh("api", f"repos/{repo}/issues", "-f", f"title={title}", "-F", f"body=@{body_file}", *label_args)
    else:
        out = _gh("api", "-X", "PATCH", f"repos/{repo}/issues/{issue}", "-F", f"body=@{body_file}", *label_args)
    return json.loads(out)


def add_sub_issue(repo: str, parent: int, sub_issue_id: int) -> None:
    """Attach the issue with database id ``sub_issue_id`` under issue number ``parent``.

    Endpoint and payload from https://docs.github.com/en/rest/issues/sub-issues#add-sub-issue :
    ``POST /repos/{owner}/{repo}/issues/{issue_number}/sub_issues`` with the integer body field ``sub_issue_id``,
    which is the issue's ``id``, not its number.
    """
    _gh("api", f"repos/{repo}/issues/{parent}/sub_issues", "-F", f"sub_issue_id={sub_issue_id}")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("note", type=Path)
    parser.add_argument("--repo", required=True, help="OWNER/NAME of the repository holding the issue")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--issue", type=int, help="number of the issue whose body is replaced")
    target.add_argument("--title", help="title of a new issue")
    parser.add_argument("--labels", default="", help="comma-separated labels; on an existing issue they replace its labels")
    parser.add_argument("--parent", type=int, help="issue number to attach the issue to as a sub-issue")
    parser.add_argument("--out", type=Path, help="folder for body.md and rendered.html (default: a new temporary folder)")
    parser.add_argument("--internal-pattern", action="append", metavar="REGEX", help="an internal-code pattern to refuse; repeatable; added to the shared list")
    parser.add_argument("--banned-terms", type=Path, help="a project's file of 'REGEX => replacement' lines; each match in the prose is refused")
    parser.add_argument("--notation", type=Path, help="the overview of a set of notes, whose symbol tables hold for this note too")
    parser.add_argument("--read", type=Path, help="the independent reader's report on this note (reader_brief.md says how it is written)")
    parser.add_argument("--browser", help="the Chromium that draws the page (default: the first one found)")
    parser.add_argument("--upload-cache", type=Path, default=DEFAULT_UPLOAD_CACHE, help="JSON cache of uploads keyed by content hash")
    parser.add_argument("--publish", action="store_true", help="upload, then create or edit the issue (default: dry run)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the steps in the module docstring; 1 on a refusal."""
    args = parse_args(argv)
    note = args.note.resolve()
    patterns = internal_patterns(args.internal_pattern)
    cache = json.loads(args.upload_cache.read_text()) if args.upload_cache.exists() else {}
    out_dir = (args.out or Path(tempfile.mkdtemp(prefix="results-note-"))).resolve()  # the browser opens the page by its full address
    out_dir.mkdir(parents=True, exist_ok=True)
    text = note.read_text()
    local = {PLACEHOLDER_URL.format(name=path.name): path for path in _local_images(shareable_text(text), note.parent)}
    try:
        terms = load_banned_terms(args.banned_terms) if args.banned_terms else []
        notation = shareable_text(args.notation.read_text()) if args.notation else ""
        posted = _gh("api", f"repos/{args.repo}/issues/{args.issue}", "--jq", ".body") if args.issue else ""
        (out_dir / "posted.md").write_text(posted)
        refuse_data_links(shareable_text(text), posted)  # ahead of the body, whose own refusal of a local file asks for a commit
        draft = build_body(text, note.parent, patterns, lambda path: PLACEHOLDER_URL.format(name=path.name), terms, notation)
        (out_dir / "body.md").write_text(draft)
        rendered = render_markdown(draft, args.repo)
        counts = check_render(rendered)
        page, pdf = github_page.draw(rendered, args.title or note.stem, local, out_dir, args.browser)
        print(f"[publish_issue] {counts.inline} inline and {counts.display} display formulas drawn as GitHub's page draws them: {page} and {pdf}")
        own = hashlib.sha256(str(note).encode()).hexdigest()[:8]  # a folder may serve more than one note
        lengths = out_dir / f"first_lengths_{own}.json"
        if not lengths.exists():
            lengths.write_text(json.dumps(section_lengths(draft)))
        first_body = out_dir / f"first_body_{own}.md"
        if not first_body.exists():
            first_body.write_text(posted or draft)
        print(f"[publish_issue] length: {growth(json.loads(lengths.read_text()), section_lengths(draft))}")
        drawn_file = args.upload_cache.with_name(DRAWN_PAGES)
        drawn = json.loads(drawn_file.read_text()) if drawn_file.exists() else {}
        mark = hashlib.sha256(pdf.read_bytes()).hexdigest()[:12]
        drawn[mark] = sections(draft)
        drawn_file.parent.mkdir(parents=True, exist_ok=True)
        drawn_file.write_text(json.dumps(drawn))
        if (exam := note.parent / EXAM_RESULT).is_file():
            print(f"[publish_issue] {exam_report(exam, drawn, mark, sections(draft))}")
        refuse_unread_form(shareable_text(text), posted)
        refuse_results_before_there_are_any(shareable_text(text), posted)
        refuse_dropped_formulas(draft, first_body.read_text(), out_dir / FORMULAS_GONE)
        refuse_results_in_text(shareable_text(text), posted)
        refuse_passing_words(shareable_text(text), posted)
        refuse_unfinished(note, out_dir / "posted.md", new=args.issue is None)
        report = args.read.read_text() if args.read else ""
        if left := unread(draft, posted, report):
            write_brief(out_dir, pdf, left, draft, posted)
            with (out_dir / "asked.md").open("a") as asked:  # every body a reader was sent
                asked.write(draft)
            print(f"[publish_issue] {len(left)} sections that nobody has read; the reader's brief: {out_dir / 'reader_brief.md'}")
        if args.publish:
            asked = out_dir / "asked.md"
            refuse_unread(draft, posted, report, asked.read_text() if asked.exists() else "")
            refuse_unaccepted_pictures(list(local.values()), cache)
    except (NoteRefusedError, github_page.PageError) as refusal:
        print(f"[publish_issue] REFUSED: {refusal}\n[publish_issue] nothing was posted.")
        return 1
    if not args.publish:
        print("[publish_issue] dry run: nothing uploaded or posted (pass --publish).")
        return 0
    if report:
        print(f"[publish_issue] the reader's report:\n{report}")
    repo_id = _gh("api", f"repos/{args.repo}", "--jq", ".id").strip()
    (out_dir / "body.md").write_text(build_body(text, note.parent, patterns, lambda path: upload(path, repo_id, cache, args.upload_cache), terms, notation))
    labels = [label for label in args.labels.split(",") if label]
    issue = post_issue(args.repo, out_dir / "body.md", issue=args.issue, title=args.title, labels=labels)
    print(f"[publish_issue] {issue['html_url']}")
    if args.parent is not None:
        add_sub_issue(args.repo, args.parent, int(str(issue["id"])))
        print(f"[publish_issue] attached as a sub-issue of #{args.parent}")
    for line in story_reminders(story_pages(args.repo), args.issue):
        print(f"[publish_issue] {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
