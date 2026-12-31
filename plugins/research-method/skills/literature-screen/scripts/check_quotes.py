"""Check a literature reading note, or a screen table, against the papers' own text.

Usage: python3 -I check_quotes.py <note.md> --papers <dir> [--opening-share 0.12] [--min-words 4] [--verbose]

<dir> holds one folder per paper, each with every text version of it (``pdftotext -layout`` and plain ``pdftotext``).
A paper section of the note is a ``## `` heading that names its folder (``folder `name` ``); a heading that also says
NOT READ IN FULL marks a paper whose full text was not read. The note is REFUSED (exit 1) when:

1. a quote ("...", at least --min-words words) is not in any paper's text, or, inside a paper section, not in that
   paper's own folder. Text is matched on letters and digits only, so line breaks, hyphenation, ligatures and quote
   marks do not matter; an ellipsis marks omitted text, and the fragments must occur in order in one paper. With
   --notes, every quote must also be (part of) a quote of those notes, and each of them must pass this check itself;
2. a paper section holds verdict words but no quote found past the paper's opening share (title, abstract,
   introduction): a verdict on a method rests on its method or experiment sections;
3. a paper section marked NOT READ IN FULL (folder named or not) holds verdict words; on its "Not read because" line
   only the words for a failed download are allowed: an unread paper gets no verdict;
4. outside paper sections, a table row with verdict words, and every row of a table with a "verdict" column, must
   name its paper's folder in backticks and quote that paper past its opening; a prose line with verdict words must
   quote some paper past its opening. Prose lines under a "My reading" line are exempt only in a note with read paper
   sections: there they are the labelled inference drawn from the quoted sections above. Table rows are never exempt;
5. a paper marked NOT READ IN FULL has no record that its search is finished: its heading names its folder, and that
   folder's fetch.json (fetch_paper.py) is of a paper by the author in the heading, shows every route done and no text found. A text that is there is to be read;
6. in a note with paper sections, every section is about one paper or is the closing "## Across ..." section: a
   paper written up without its folder or its NOT READ IN FULL mark is refused, not taken for a summary.

Exit 0 means PASS. The summary line (papers read of papers wanted, quotes found, opening-only quotes, paper sections, verdict) is what a reader
reports back.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field, replace
from itertools import pairwise
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_paper import RECORD, unfinished

DEFAULT_OPENING_SHARE = 0.12  # first 12% of a paper's text: title, abstract, introduction in the papers checked 8 Dec 2026
DEFAULT_MIN_WORDS = 4  # a shorter quoted string is a name, a term or a formula, not a claim
DEFAULT_VERDICT_WORDS = (
    "keep,kept,drop,dropped,try,fail,fails,failed,pass,passes,passed,survive,survives,survivor,survivors,reject,rejects,rejected,"
    "include,exclude,excluded,unsuitable,verdict,principled,unprincipled,promising"
)
QUOTE_PATTERN = re.compile(r'"([^"\n]{10,})"|“([^”\n]{10,})”')  # straight or curly double quotes, any length
ELLIPSIS_PATTERN = re.compile(r"\.\s?\.\s?\.|…")
WORD_PATTERN = re.compile(r"[^\W\d_]{2,}")  # a word has at least two letters; symbols and numbers alone are not words
FOLDER_PATTERN = re.compile(r"folder `([^`]+)`")
NOT_READ_MARK = "NOT READ IN FULL"
MY_READING_PATTERN = re.compile(r"^[\W_]*my reading\b", re.IGNORECASE)
NOT_READ_REASON_PATTERN = re.compile(r"^[\W_]*not read because\b", re.IGNORECASE)  # the one line an unread paper's section may hold
ACCESS_PATTERN = re.compile(r"\b(?:download|fetch|request|access)\w*\s+fail(?:s|ed)?\b|\bfail(?:s|ed)?\s+to\s+(?:download|fetch|access|get|open)\b", re.IGNORECASE)
# ^ the only failure a "Not read because" line may name: getting the paper, never the method
SYNTHESIS_HEADING_PATTERN = re.compile(r"^##\s+Across\b", re.IGNORECASE)  # the closing section of a reading note
VERDICT_COLUMN = "verdict"  # a table whose header has this column is a verdict table: every row needs its quote
BACKTICK_PATTERN = re.compile(r"`([^`]+)`")
TABLE_SEPARATOR_PATTERN = re.compile(r"^\|?\s*:?-{3,}")


def match_key(text: str) -> str:
    """Letters and digits only, lower case, compatibility forms folded (ligatures, soft hyphens and line breaks vanish)."""
    return "".join(ch for ch in unicodedata.normalize("NFKC", text).lower() if ch.isalnum())


@dataclass(frozen=True)
class Paper:
    """One paper's text versions, each reduced to its match key."""

    folder: str
    versions: dict[str, str]

    def position(self, fragments: list[str]) -> float | None:
        """Relative position (0-1) of the latest place where the fragments occur in order, over all versions; None if nowhere.

        The latest place, because authors repeat method sentences in the abstract: one occurrence past the opening is enough.
        """
        starts = [(start, len(text)) for text in self.versions.values() if (start := latest_start(text, fragments)) is not None]
        return max((start / max(length, 1) for start, length in starts), default=None)


def latest_start(text: str, fragments: list[str]) -> int | None:
    """Latest position in text where the fragments begin and then occur in order; None if nowhere."""
    best = None
    start = text.find(fragments[0])
    while start >= 0:
        if in_order(text, fragments, start):
            best = start
        start = text.find(fragments[0], start + 1)
    return best


def in_order(text: str, fragments: list[str], start: int) -> bool:
    """True when the fragments occur one after another in text, the first at start."""
    end = start + len(fragments[0])
    for fragment in fragments[1:]:
        found = text.find(fragment, end)
        if found < 0:
            return False
        end = found + len(fragment)
    return True


@dataclass(frozen=True)
class Quote:
    """A quote of the note, where it sits and where it was found."""

    line: int
    text: str
    found_in: dict[str, float]  # folder -> relative position in that paper


@dataclass
class Section:
    """A ``##`` section of the note (the preamble is section 0)."""

    heading: str
    start: int
    lines: list[tuple[int, str]] = field(default_factory=list)

    @property
    def folder(self) -> str | None:
        """The paper folder this section is about, if it names one."""
        found = FOLDER_PATTERN.search(self.heading)
        return found.group(1) if found else None

    @property
    def unread(self) -> bool:
        """True when the heading marks the paper as not read in full."""
        return NOT_READ_MARK.lower() in self.heading.lower()

    @property
    def about_one_paper(self) -> bool:
        """A paper section: its heading names the paper's folder, or marks a paper as not read in full."""
        return self.folder is not None or self.unread


@dataclass(frozen=True)
class Settings:
    """Thresholds of one check run."""

    opening_share: float
    min_words: int
    verdict_pattern: re.Pattern[str]
    papers_dir: Path
    notes: tuple[str, ...] | None = None  # match keys of the quotes in checked notes a quote must come from (None: not required)


def load_papers(papers_dir: Path) -> dict[str, Paper]:
    """Every folder under papers_dir with at least one .txt, keyed by folder name."""
    if not papers_dir.is_dir():
        raise SystemExit(f"papers folder {papers_dir} does not exist: pass --papers <dir> holding one folder per paper with its pdftotext output")
    papers = {}
    for folder in sorted(p for p in papers_dir.iterdir() if p.is_dir()):
        versions = {t.name: key for t in sorted(folder.glob("*.txt")) if (key := match_key(t.read_text(errors="ignore")))}
        if versions:
            papers[folder.name] = Paper(folder.name, versions)
    return papers


def split_sections(note: str) -> list[Section]:
    """Split the note at its ``## `` headings; deeper headings stay inside their section."""
    sections = [Section(heading="", start=1)]
    for number, line in enumerate(note.splitlines(), start=1):
        if line.startswith("## "):
            sections.append(Section(heading=line, start=number))
        else:
            sections[-1].lines.append((number, line))
    return sections


def is_claim(quote: str, min_words: int) -> bool:
    """A quote long enough to carry a claim, and not the note's own inference label."""
    return len(WORD_PATTERN.findall(quote)) >= min_words and not MY_READING_PATTERN.match(quote)


def fragments_of(quote: str) -> list[str]:
    """Match keys of the quote's ellipsis fragments, in order; leftover punctuation dropped."""
    return [key for f in ELLIPSIS_PATTERN.split(quote) if (key := match_key(f))]  # every piece with a letter or digit, one word or a number included


def find_quote(quote: str, papers: dict[str, Paper]) -> dict[str, float]:
    """Folders whose text holds every ellipsis fragment of the quote, with the position of the first fragment."""
    fragments = fragments_of(quote)
    if not fragments:
        return {}
    found = {}
    for name, paper in papers.items():
        position = paper.position(fragments)
        if position is not None:
            found[name] = position
    return found


def quotes_in(lines: list[tuple[int, str]], papers: dict[str, Paper], min_words: int) -> list[Quote]:
    """Every claim-sized quote in the lines, with where it was found."""
    out = []
    for number, line in lines:
        for match in QUOTE_PATTERN.finditer(line):
            text = match.group(1) or match.group(2)
            if is_claim(text, min_words):
                out.append(Quote(number, text, find_quote(text, papers)))
    return out


def past_opening(quote: Quote, settings: Settings, folder: str | None = None) -> bool:
    """True when the quote was found past the opening share (in the given folder, if one is named)."""
    places = {folder: quote.found_in[folder]} if folder in quote.found_in else ({} if folder else quote.found_in)
    return any(pos >= settings.opening_share for pos in places.values())


def note_problems(quotes: list[Quote], settings: Settings) -> list[str]:
    """Rule 1 with --notes: every quote must also be one of the quotes of the checked notes (or a part of one)."""
    if settings.notes is None:
        return []
    out = []
    for q in quotes:
        fragments = fragments_of(q.text)
        if not any(latest_start(note_quote, fragments) is not None for note_quote in settings.notes):
            out.append(f'line {q.line}: quote not in any checked note: copy it from the note that read the paper: "{q.text[:90]}"')
    return out


def unfinished_search(section: Section, papers: dict[str, Paper], papers_dir: Path) -> str:
    """Rule 5: why this unread paper may not stand as unread yet; "" when every route was tried and gave no text."""
    remedy = 'run fetch_paper.py "<title>" --author <surname> --out <papers>/<folder>'
    if not section.folder:
        return f"names no folder with the record of its search: {remedy}, and name the folder in the heading"
    if section.folder in papers:
        return f"but its text is there, in `{section.folder}`: read it"
    path = papers_dir / section.folder / RECORD
    try:
        record = json.loads(path.read_text())
        author, text, left = record["author"], record["text"], unfinished(record["routes"])
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        return f"but `{section.folder}` holds no whole {RECORD}: {remedy}"
    named = {match_key(word) for word in re.findall(r"\w+", FOLDER_PATTERN.sub("", section.heading))}
    if any(match_key(part) not in named for part in re.findall(r"\w+", author)):
        return f"but the search in `{section.folder}` was for a paper by {author}, whom the heading does not name: {remedy}"
    if text:
        return f"but its search found a text, which is not in `{section.folder}` any more: {remedy}"
    return f"but its search is not finished ({', '.join(left)}): run the same fetch_paper.py command again" if left else ""


def check_paper_section(section: Section, papers: dict[str, Paper], settings: Settings) -> tuple[list[Quote], list[str]]:
    """Rules 1-3 for one paper section."""
    folder = section.folder or ""
    problems = []
    if section.unread and (why := unfinished_search(section, papers, settings.papers_dir)):
        problems.append(f"line {section.start}: paper marked {NOT_READ_MARK} {why}")
    if folder not in papers and not section.unread:
        problems.append(
            f"line {section.start}: folder `{folder}` has no .txt under the papers folder: "
            f"convert the PDF (pdftotext -layout and plain pdftotext) into it, or mark the heading {NOT_READ_MARK}"
        )
    quotes = quotes_in(section.lines, papers, settings.min_words)
    for q in quotes:
        if folder not in q.found_in:
            where = f" (found in {', '.join(q.found_in)})" if q.found_in else ""
            problems.append(f'line {q.line}: quote not in the text of `{folder}`{where}: copy it word for word from this paper: "{q.text[:90]}"')
    heading = FOLDER_PATTERN.sub("", section.heading)
    lines = [ACCESS_PATTERN.sub("", line) if NOT_READ_REASON_PATTERN.match(line.strip()) else line for _, line in section.lines]
    has_verdict = bool(settings.verdict_pattern.search(" ".join([heading, *lines])))
    if section.unread and has_verdict:
        problems.append(
            f"line {section.start}: paper marked {NOT_READ_MARK} carries verdict words: read it in full first, or remove every verdict on it "
            "(the reason it was not read goes on one line starting 'Not read because')"
        )
    if not section.unread and has_verdict and not any(past_opening(q, settings, folder) for q in quotes):
        problems.append(
            f"line {section.start}: verdict words but no quote from past the opening {settings.opening_share:.0%} of `{folder}`: "
            "quote the method or experiment sections the verdict rests on"
        )
    return quotes, problems


def table_header_lines(lines: list[tuple[int, str]]) -> set[int]:
    """Line numbers of table header rows (the row just above a separator row)."""
    headers = set()
    for (number, line), (_, following) in pairwise(lines):
        if line.lstrip().startswith("|") and TABLE_SEPARATOR_PATTERN.match(following.strip()):
            headers.add(number)
    return headers


def check_other_section(section: Section, papers: dict[str, Paper], settings: Settings, inference_allowed: bool, unread: set[str]) -> tuple[list[Quote], list[str]]:
    """Rules 1 and 4 for a section that is not about one paper (preamble, synthesis, screen table)."""
    problems = []
    headers = table_header_lines(section.lines)
    in_my_reading = verdict_table = False
    quotes = []
    heading = [(section.start, section.heading.removeprefix("## "))] if section.heading else []  # a heading can carry a verdict too
    for number, line in heading + section.lines:
        stripped = line.strip()
        if MY_READING_PATTERN.match(stripped):
            in_my_reading = True
        if number in headers:
            verdict_table = VERDICT_COLUMN in [cell.strip().lower() for cell in stripped.strip("|").split("|")]
        elif not stripped.startswith("|"):
            verdict_table = False
        line_quotes = quotes_in([(number, line)], papers, settings.min_words)
        quotes += line_quotes
        missing = [q for q in line_quotes if not q.found_in]
        problems += [f"line {q.line}: quote not in any paper's text: copy it word for word from the paper, or fetch that paper's full text: \"{q.text[:90]}\"" for q in missing]
        is_row = stripped.startswith("|")
        is_verdict = (is_row and verdict_table) or bool(settings.verdict_pattern.search(line))
        if number in headers or TABLE_SEPARATOR_PATTERN.match(stripped) or not is_verdict:
            continue
        if is_row:
            named = [name for name in BACKTICK_PATTERN.findall(line) if name in papers]
            if not named:
                problems.append(f"line {number}: table row with verdict words names no paper folder: put the paper's folder in backticks, as `folder`")
            elif not any(past_opening(q, settings, named[0]) for q in line_quotes):  # the row's own paper is the first folder it names
                problems.append(
                    f"line {number}: table row with verdict words but no quote from past the opening of `{named[0]}`: put the quote it rests on in the row, from a checked note"
                )
        elif any(name in unread for name in BACKTICK_PATTERN.findall(line)):
            problems.append(f"line {number}: verdict words on a paper marked {NOT_READ_MARK}: an unread paper gets no verdict, here or in its own section")
        elif not (in_my_reading and inference_allowed) and not any(past_opening(q, settings) for q in line_quotes):
            problems.append(f"line {number}: line with verdict words but no quote from past a paper's opening: put the quote it rests on in the same line, from a checked note")
    return quotes, problems


def check_note(note: str, papers: dict[str, Paper], settings: Settings) -> tuple[list[Quote], list[str], tuple[int, int]]:
    """All rules over one note: (quotes, problems, (papers read, paper sections))."""
    sections = split_sections(note)
    paper_sections = [s for s in sections if s.about_one_paper]
    read_sections = [s for s in paper_sections if not s.unread]
    quotes: list[Quote] = []
    problems: list[str] = []
    for section in sections:
        if section.about_one_paper:
            q, p = check_paper_section(section, papers, settings)
        elif paper_sections and section.heading and not SYNTHESIS_HEADING_PATTERN.match(section.heading):
            remedy = f"name its folder, as folder `name`, or mark the heading {NOT_READ_MARK}"
            q, p = [], [f"line {section.start}: a section of a reading note is about one paper ({remedy}) or is the closing '## Across the papers'"]
        else:
            unread = {s.folder for s in paper_sections if s.unread and s.folder}
            q, p = check_other_section(section, papers, settings, inference_allowed=bool(read_sections), unread=unread)
        quotes += q
        problems += p
    return quotes, problems + note_problems(quotes, settings), (len(read_sections), len(paper_sections))


def main(argv: list[str] | None = None) -> int:
    """Run the check and print its report; return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("note", type=Path)
    parser.add_argument("--papers", type=Path, required=True, help="folder holding one sub-folder of .txt versions per paper")
    parser.add_argument("--opening-share", type=float, default=DEFAULT_OPENING_SHARE, help="share of a paper's text counted as its opening (abstract, introduction)")
    parser.add_argument("--min-words", type=int, default=DEFAULT_MIN_WORDS, help="shortest quote, in words of two letters or more, that is checked")
    parser.add_argument("--verdict-words", default=DEFAULT_VERDICT_WORDS, help="comma-separated words that mark a verdict")
    parser.add_argument("--notes", type=Path, nargs="+", default=[], help="checked reading notes every quote must come from (for a verdict table)")
    parser.add_argument("--verbose", action="store_true", help="list every quote, found ones included")
    args = parser.parse_args(argv)
    words = [w.strip() for w in args.verdict_words.split(",") if w.strip()]
    verdict_pattern = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, words)) + r")(?![\w-])", re.IGNORECASE)  # "single-pass" is no verdict
    settings = Settings(args.opening_share, args.min_words, verdict_pattern, args.papers)
    papers = load_papers(args.papers)
    note_refusals, of_notes, unnamed = [], [0, 0], ""
    if args.notes:
        note_quotes = []
        for path in args.notes:
            found, refused, counted = check_note(path.read_text(), papers, settings)
            of_notes = [sum(pair) for pair in zip(of_notes, counted, strict=True)]
            note_refusals += [f"{path}: REFUSED by this check ({len(refused)} problems): fix the note first, then take quotes from it"] if refused else []
            note_quotes += [match_key(q.text) for q in found if q.found_in]
        settings = replace(settings, notes=tuple(note_quotes))
        named = {section.folder for path in args.notes for section in split_sections(path.read_text())}
        if left_out := sorted(folder.name for folder in args.papers.iterdir() if folder.is_dir() and folder.name not in named):
            unnamed = f"; in no note: {', '.join(left_out)}"
    quotes, problems, (n_read, n_paper_sections) = check_note(args.note.read_text(), papers, settings)
    problems = note_refusals + problems
    n_read, n_paper_sections = n_read + of_notes[0], n_paper_sections + of_notes[1]
    opening_only = [q for q in quotes if q.found_in and not past_opening(q, settings)]
    for q in quotes:
        if not q.found_in:
            print(f"MISSING  line {q.line:4}  {q.text[:100]}")
        elif q in opening_only:
            print(f"OPENING  line {q.line:4}  {', '.join(q.found_in):24} {q.text[:80]}")
        elif args.verbose:
            print(f"FOUND    line {q.line:4}  {', '.join(q.found_in):24} {q.text[:80]}")
    for problem in problems:
        print(f"REFUSED  {problem}")
    found = sum(bool(q.found_in) for q in quotes)
    verdict = "PASS" if not problems else f"REFUSED ({len(problems)} problems)"
    share = f"{settings.opening_share:.0%}"
    counts = f"{found} of {len(quotes)} quotes found; {len(opening_only)} only in a paper's opening {share}"
    print(f"\nPapers read: {n_read} of {n_paper_sections} wanted; {counts}; papers on disk: {len(papers)}{unnamed}; {verdict}")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
