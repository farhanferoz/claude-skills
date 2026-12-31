"""Get the full text of one paper by every open route, and keep a record of what was tried.

Usage: python3 -I fetch_paper.py "<title>" --author <surname> --out papers/<folder> [--doi <doi>] [--url <a known copy> ...]

Routes, in order (`Route`): copies given with --url (an address, or a file on this machine); every location OpenAlex lists for the paper; Semantic Scholar; arXiv;
Europe PMC; the files behind each landing page (repositories name them in the page, DSpace also in its interface); the Wayback Machine for every address that failed;
the paper's other versions (working paper, preprint: the same author, a like title) by the same ways; and what the owner has open in their own browser
(from_browser.py; $BROWSER_HOST names the machine, "local" for this one). The addresses of one route are asked side by side, one at a time for each host.

The first PDF with the title and the author on its first pages is kept, converted twice (pdftotext -layout and plain). One with the title alone, or the author and
most words of the title, is kept only when every route is finished, and the message says to compare it; if it is another paper, take its files out of the folder and
run again with --reject <its address>. A scan without text is read by OCR. `<folder>/fetch.json` records each address, its answer and each
route's end.

Exit 0: the text is there. Exit 1: no open copy, every route finished; the message lists the addresses a person can open in a browser. Exit 2: a route was cut short
(rate limit, no answer): run the same command again later, the paper is NOT shown to be out of reach; what gave no answer in three runs, ten minutes apart or more,
counts as closed. `fetch_paper.py --waiting papers/` lists, for all papers at once, the addresses only a person can open. Only open copies are asked for: a login, a
payment or a robot check is recorded as such and never worked around. Keys, both optional: S2_API_KEY, OPENALEX_API_KEY.
"""

from __future__ import annotations

import argparse
import html
import http.client
import ipaddress
import json
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from difflib import SequenceMatcher
from enum import StrEnum
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import from_browser

AGENT = "literature-screen/1.0"
TIMEOUT_S = 25.0
WAITS_S = (5.0, 15.0)  # pauses before each new try after a rate limit or a server's failure
RATE_LIMITED, SERVER_ERROR = 429, 500  # HTTP statuses that say "later", not "no"
NO_SUCH_TITLE = 404  # what Semantic Scholar answers to a title that it does not hold
SAME_TITLE, LIKE_TITLE = 0.9, 0.55  # share of a title's letters in common: the same paper; another version of it, if the author is the same
FEWEST_WORDS_A_PAGE = 50  # a page image has almost no text layer
RECORD = "fetch.json"
LATE = "later"  # how the answer of an address begins that may still come
MOST_RUNS, RUN_GAP_S = 3, 600  # what gave no answer in this many runs, so far apart, is closed
REJECTED = "another paper, by the reader's own eyes"
UNREADABLE = "a file that cannot be read"
CLOSED = f"no answer in {MOST_RUNS} runs"
OPENING = 6000  # characters of a paper that hold its title and authors, a cover page before them included
SHORT_WORD = 3  # letters; words up to this length stand in every text
MOST_OF_TITLE = 0.6  # share of the title's longer words in the opening of another version
HOSTS_AT_ONCE = 8
WAYBACK = "https://web.archive.org/web/2id_/"  # the oldest-to-newest search picks the nearest capture; id_ gives the file as it was
OCR = """
import glob, sys
from rapidocr_onnxruntime import RapidOCR
read = RapidOCR()
for page in sorted(glob.glob(sys.argv[1] + "/*.pgm")):
    boxes = sorted(read(page)[0] or [], key=lambda box: (round(box[0][0][1] / 18), box[0][0][0]))
    print("\\n".join(box[1] for box in boxes) + "\\f")
"""


class Route(StrEnum):
    """Where a copy is looked for."""

    GIVEN = "given"
    OPENALEX = "openalex"
    SEMANTIC_SCHOLAR = "semantic scholar"
    ARXIV = "arxiv"
    EUROPE_PMC = "europe pmc"
    LANDING_PAGES = "landing pages"
    WAYBACK = "wayback"
    OTHER_VERSIONS = "other versions"
    BROWSER = "browser"


class Match(StrEnum):
    """How a text was recognised as the paper."""

    TITLE = "title and author"
    LOOSE = "another version or another paper: compare title and author"  # kept only when every route is finished and none had the title and the author
    ALREADY_HERE = "already in the folder"


class End(StrEnum):
    """How a route ended."""

    DONE = "done"
    CUT_SHORT = "cut short"


class Later(Exception):
    """The server asked to come back later, or did not answer."""


@dataclass
class Record:
    """What was tried for one paper."""

    title: str
    author: str
    text: str = ""  # the address the text came from, "" while there is none
    kind: str = ""  # "pdf" or "scan"
    match: str = ""  # how the text was recognised: `Match`
    routes: dict[str, str] = field(default_factory=dict)
    tried: dict[str, str] = field(default_factory=dict)  # address -> answer
    late_runs: dict[str, list[str]] = field(default_factory=dict)  # address or route -> times of the runs in which it gave no answer

    def closed(self, name: str) -> bool:
        """Notes that ``name`` gave no answer now; True once that has happened often enough, far enough apart."""
        times, now = self.late_runs.setdefault(name, []), datetime.now(UTC)
        if not times or (now - datetime.fromisoformat(times[-1])).total_seconds() >= RUN_GAP_S:
            times.append(now.isoformat(timespec="seconds"))
        return len(times) >= MOST_RUNS


def letters(text: str) -> str:
    """Letters and digits only, lower case, accents off."""
    return "".join(c for c in unicodedata.normalize("NFKD", text).lower() if c.isalnum())


def likeness(a: str, b: str) -> float:
    """Share of the letters two titles have in common, in order."""
    return SequenceMatcher(None, letters(a), letters(b), autojunk=False).ratio()


def whole_words(text: str) -> tuple[str, set[int], set[int]]:
    """The letters and digits of a text in one string, and the places in it where a word begins and where one ends."""
    joined, starts, ends = "", set(), set()
    for word in re.findall(r"\w+", text):
        starts.add(len(joined))
        joined += letters(word)
        ends.add(len(joined))
    return joined, starts, ends


def match_of(text: str, title: str, author: str) -> Match | None:
    """Whether a text is the paper: its opening holds the whole title and the author's whole name; or, loosely, the title alone, or the author with most of its longer words."""
    joined, starts, ends = whole_words(text[:OPENING])
    wanted = letters(title)
    places = [found.start() for found in re.finditer(f"(?={re.escape(wanted)})", joined)]  # over the letters, so that a word broken at a line's end still fits
    titled = any(place in starts and place + len(wanted) in ends for place in places)
    words = {letters(word) for word in re.findall(r"\w+", text[:OPENING])}
    by_author = all(letters(part) in words for part in re.findall(r"\w+", author))
    if titled and by_author:
        return Match.TITLE
    named = [letters(word) for word in re.findall(r"\w+", title) if len(word) > SHORT_WORD]
    mostly = by_author and named and sum(word in words for word in named) >= MOST_OF_TITLE * len(named)
    return Match.LOOSE if titled or mostly else None


def is_public(url: str) -> bool:
    """Whether an address that a page or a database named is one of the open web: http or https, and no machine of the local network."""
    try:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return False
        found = socket.getaddrinfo(parts.hostname, None)
    except (ValueError, UnicodeError):
        return False
    except OSError:
        return True  # not found now: the request itself says why
    return all(ipaddress.ip_address(place[4][0].split("%")[0]).is_global for place in found)


def headers_of(url: str) -> dict[str, str]:
    """The request's headers, with the user's own Semantic Scholar key where one is set."""
    key = os.environ.get("S2_API_KEY")
    return {"User-Agent": AGENT} | ({"x-api-key": key} if key and urllib.parse.urlsplit(url).netloc == "api.semanticscholar.org" else {})


def ask(url: str) -> tuple[bytes, str]:
    """The answer to one address and the address it came from; waits and asks again where the server says later."""
    for tries, wait in enumerate((*WAITS_S, None)):
        busy = False
        try:
            with urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(url, safe=":/?#[]@!$&'()*+,;=%~"), headers=headers_of(url)), timeout=TIMEOUT_S) as answer:
                return answer.read(), answer.geturl()
        except urllib.error.HTTPError as error:
            if error.code != RATE_LIMITED and error.code < SERVER_ERROR:
                raise
            reason, busy = f"HTTP {error.code}", error.code == RATE_LIMITED
        except urllib.error.URLError as error:
            if isinstance(error.reason, ssl.SSLCertVerificationError) or getattr(error.reason, "errno", None) == socket.EAI_NONAME:
                raise ValueError(str(error.reason)) from error  # a wrong certificate or a host that does not exist: asking again changes nothing
            reason = str(error)
        except (TimeoutError, ConnectionError, http.client.IncompleteRead) as error:
            reason = str(error)
        if wait is None or (tries and not busy):  # a server that fails or is silent is asked twice a run, a busy one to the end of the waits
            raise Later(reason)
        time.sleep(wait)
    raise Later("no answer")


def words_of(pdf: Path) -> tuple[str, int]:
    """The plain text of a PDF and its number of pages."""
    text = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=False).stdout
    return text, max(text.count("\f"), 1)


def read_scan(pdf: Path) -> str:
    """The text of a scan by OCR (rapidocr, fetched by uv on first use).

    Raises:
        Later: no uv on this machine, or the reading failed: the file is there all the same.
    """
    if not shutil.which("uv"):
        raise Later("a scan, and this machine has no uv to read it with")
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(["pdftoppm", "-r", "200", "-gray", str(pdf), f"{folder}/p"], capture_output=True, check=False)
        if not any(Path(folder).iterdir()):
            return ""  # a broken file has no pages
        done = subprocess.run(
            ["uv", "run", "--no-project", "--python", "3.12", "--with", "rapidocr-onnxruntime", "python", "-c", OCR, folder], capture_output=True, text=True, check=False
        )
        if done.returncode:
            raise Later(f"a scan that could not be read: {done.stderr.strip()[-200:]}")
        return done.stdout


def answer_of(url: str) -> tuple[bytes, str]:
    """The content and its final address, or nothing and the reason."""
    try:
        return ask(url)
    except Later as reason:
        return b"", f"{LATE}: {reason}"
    except (OSError, ValueError, http.client.HTTPException) as error:
        return b"", f"refused: {type(error).__name__} {error}"


# what one route can meet: no answer, a refusal, or an answer of another form than expected; none may end the search or lose its record
FAULTS = (Later, KeyError, TypeError, AttributeError, ValueError, OSError, http.client.HTTPException, ET.ParseError)


class Search:
    """One paper's search: the addresses found so far and the record of their answers."""

    def __init__(self, record: Record, folder: Path) -> None:
        """Keeps ``record`` up to date while looking; a file is written into ``folder``."""
        self.record, self.folder, self.pages, self.versions = record, folder, [], []
        self.late: list[str] = []  # what a step could not ask while the rest of it went on
        self.loose: tuple[str, bytes, str, str] | None = None  # the first loose match: address, content, text, kind

    def keep(self, url: str, content: bytes) -> bool:
        """Keeps a PDF that is this paper, with its text; says why not otherwise, and remembers the first loose match."""
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "found.pdf"
            path.write_bytes(content)
            text, pages = words_of(path)
            kind = "pdf"
            if len(text.split()) < FEWEST_WORDS_A_PAGE * pages:
                try:
                    text, kind = read_scan(path), "scan"
                except Later as reason:
                    self.record.tried[url] = f"{LATE}: {reason}"
                    self.late.append(str(reason))
                    return False
            match = match_of(text, self.record.title, self.record.author)
            if match is None:
                self.record.tried[url] = "another paper" if text.strip() else UNREADABLE
                return False
        if match is Match.LOOSE:
            self.record.tried[url] = str(match)
            self.loose = self.loose or (url, content, text, kind)
            return False
        self.write(url, content, text, kind, match)
        return True

    def write(self, url: str, content: bytes, text: str, kind: str, match: Match) -> None:
        """Puts the file and its two texts into the folder and into the record."""
        target = self.folder / f"{self.folder.name}.pdf"
        target.write_bytes(content)
        layout = subprocess.run(["pdftotext", "-layout", str(target), "-"], capture_output=True, text=True, check=False).stdout if kind == "pdf" else text
        target.with_suffix(".txt").write_text(layout)
        target.with_name(f"{target.stem}_raw.txt").write_text(text)
        self.record.tried[url] = f"the text, {len(text.split())} words"
        self.record.text, self.record.kind, self.record.match = url, kind, match

    def first(self, urls: list[str], named_by_user: bool = False) -> bool:
        """Asks the addresses, hosts side by side, and judges the answers in the order given; True once the paper's text is kept.

        An address that a page or a database names is asked only if it is one of the open web; one that the user names is asked as it is.
        """
        new = [url for url in dict.fromkeys(urls) if url and url not in self.record.tried]
        for url in [url for url in new if not named_by_user and not is_public(url)]:
            self.record.tried[url] = "not asked: no address of the open web"
            new.remove(url)
        by_host = defaultdict(list)
        for url in new:
            by_host[urllib.parse.urlsplit(url).netloc].append(url)
        with ThreadPoolExecutor(HOSTS_AT_ONCE) as pool:
            answers = {url: answer for found in pool.map(lambda same: [(url, answer_of(url)) for url in same], by_host.values()) for url, answer in found}
        got = False
        for url in new:
            content, final = answers[url]
            if got:
                self.record.tried[url] = "not needed"
            elif not content:
                self.record.tried[url] = final
            elif content.startswith(b"%PDF"):
                got = self.keep(url, content)
            else:
                self.record.tried[url] = "a page, no file"
                self.pages.append((final, content.decode("utf-8", errors="replace")))
        for url in new:
            if self.record.tried[url].startswith(LATE) and self.record.closed(url):
                self.record.tried[url] = f"refused: {CLOSED}, the last: {self.record.tried[url]}"
        if not got and (late := [url for url in new if self.record.tried[url].startswith(LATE)]):
            raise Later(f"no answer yet from {', '.join(sorted({urllib.parse.urlsplit(url).netloc for url in late}))}")
        return got

    def given(self, copies: list[str]) -> bool:
        """The copies that the user names: files of this machine first, then addresses, asked as they are."""
        files = [copy for copy in copies if "://" not in copy]
        return any(self.keep(copy, Path(copy).read_bytes()) for copy in files) or self.first([copy for copy in copies if copy not in files], named_by_user=True)

    def openalex(self) -> list[str]:
        """Every location of the paper; those of like-titled works by the author are put aside as its other versions."""
        found, aside = [], []
        key = f"&api_key={os.environ['OPENALEX_API_KEY']}" if os.environ.get("OPENALEX_API_KEY") else ""
        title = re.sub(r"[^\w\s-]", " ", self.record.title)
        longest = " ".join(sorted(title.split(), key=len)[-3:])
        by_words = f"filter=raw_author_name.search:{urllib.parse.quote(self.record.author)},title.search:{urllib.parse.quote(longest)}"
        for query in (f"search={urllib.parse.quote(title)}", by_words):
            try:
                works = json.loads(ask(f"https://api.openalex.org/works?{query}&per-page=15{key}")[0])["results"]
            except FAULTS as reason:  # what the other question found is asked all the same
                self.late.append(f"{type(reason).__name__} {reason}")
                continue
            for work in works:
                same = likeness(work.get("title") or "", self.record.title)
                by_author = any(letters(self.record.author) in letters((a.get("author") or {}).get("display_name") or "") for a in work.get("authorships") or [])
                urls = [url for place in work.get("locations") or [] for url in (place.get("pdf_url"), place.get("landing_page_url")) if url]
                if same >= SAME_TITLE:
                    found += urls
                elif by_author and same >= LIKE_TITLE:
                    aside += urls
        self.versions = sorted(aside, key=lambda url: ".pdf" not in url.lower())
        return sorted(found, key=lambda url: ".pdf" not in url.lower())

    def semantic_scholar(self) -> list[str]:
        """The open file Semantic Scholar knows."""
        query = urllib.parse.urlencode({"query": self.record.title, "fields": "title,openAccessPdf,externalIds"})
        try:
            data = json.loads(ask(f"https://api.semanticscholar.org/graph/v1/paper/search/match?{query}")[0]).get("data", [])
        except urllib.error.HTTPError as error:
            if error.code != NO_SUCH_TITLE:
                raise Later(f"HTTP {error.code}") from error
            return []
        return [(paper.get("openAccessPdf") or {}).get("url") or "" for paper in data if likeness(paper.get("title") or "", self.record.title) >= SAME_TITLE]

    def arxiv(self) -> list[str]:
        """The arXiv version."""
        query = urllib.parse.urlencode({"search_query": f'ti:"{re.sub(r"[^\w ]", " ", self.record.title)}"', "max_results": 5})
        feed, name = ET.fromstring(ask(f"https://export.arxiv.org/api/query?{query}")[0]), "{http://www.w3.org/2005/Atom}"
        same = [e for e in feed.iter(f"{name}entry") if likeness(e.findtext(f"{name}title", ""), self.record.title) >= SAME_TITLE]
        return [e.findtext(f"{name}id", "").replace("/abs/", "/pdf/") for e in same]

    def europe_pmc(self) -> list[str]:
        """The open files Europe PMC lists."""
        query = urllib.parse.urlencode({"query": f'TITLE:"{self.record.title}"', "format": "json", "resultType": "core", "pageSize": 5})
        results = json.loads(ask(f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?{query}")[0])["resultList"]["result"]
        same = [r for r in results if likeness(r.get("title") or "", self.record.title) >= SAME_TITLE]
        return [u["url"] for r in same for u in (r.get("fullTextUrlList") or {}).get("fullTextUrl") or [] if u.get("documentStyle") == "pdf"]

    def landing_pages(self) -> list[str]:
        """The files that the pages met so far name, and those of a DSpace item; a page is read once, and a bad link or a closed interface ends nothing."""
        found, pages, self.pages = [], self.pages, []
        for address, page in pages:
            named = [tag for tag in re.findall(r"<meta[^>]+>", page) if "citation_pdf_url" in tag]
            links = [content[1] for tag in named if (content := re.search(r"""content=["']([^"']+)["']""", tag))]
            for link in links + re.findall(r"""href=["']([^"']+\.pdf(?:\?[^"']*)?)["']""", page, re.IGNORECASE)[:5]:
                try:
                    found.append(urllib.parse.urljoin(address, html.unescape(link)))
                except ValueError:
                    continue
            if item := re.match(r"(https?://[^/]+)/items/([0-9a-f-]{36})", address):
                found += self._dspace_files(item[1], item[2])
        return found

    def _dspace_files(self, site: str, item: str) -> list[str]:
        """The files of a DSpace item by the repository's own interface; its refusal or silence is noted, and the other pages are read all the same."""
        start = f"{site}/server/api/core/items/{item}/bundles"
        try:
            bundles = json.loads(ask(start)[0])["_embedded"]["bundles"]
            streams = [json.loads(ask(bundle["_links"]["bitstreams"]["href"])[0]) for bundle in bundles if bundle["name"] == "ORIGINAL"]
            return [stream["_links"]["content"]["href"] for found in streams for stream in found["_embedded"]["bitstreams"]]
        except Later as reason:
            self.late.append(f"{site}: {reason}")
            return []
        except FAULTS as error:
            self.record.tried[start] = f"refused: {type(error).__name__} {error}"
            return []

    def other_versions(self) -> bool:
        """The like-titled works of the author, by the same ways: their addresses, the files behind their pages, the Wayback Machine."""
        return bool(self.versions) and (self.first(self.versions) or self.first(self.landing_pages()) or self.first(self.wayback()))

    def wayback(self) -> list[str]:
        """Captures of every address that gave no file."""
        failed = [url for url, answer in self.record.tried.items() if answer.startswith(("refused", "a page", LATE))]
        dead = [url for url in failed if url.startswith("http") and "web.archive.org" not in url and "doi.org" not in url]
        return [WAYBACK + url for url in dead]

    def browser(self) -> bool:
        """The paper's file in the cache of the owner's browser, asked for by the end of its DOI and by the addresses met.

        Raises:
            Later: the machine does not answer now.
            from_browser.NoSuchHost: this user has set up no browser machine.
        """
        asks = [url for url in for_a_person(self.record) if "doi.org" not in url and len(urllib.parse.urlsplit(url).path) > 1]
        asks += [url.split("doi.org/")[1].split("/", 1)[-1] for url in self.record.tried if "doi.org/" in url]
        for wanted in filter(from_browser.is_exact_enough, asks):
            try:
                _, entries = from_browser.look([wanted], os.environ.get("BROWSER_HOST", from_browser.DEFAULT_HOST))
            except from_browser.NoSuchHost as error:
                if "BROWSER_HOST" in os.environ:  # the user has named one: it is out of reach now
                    raise Later(str(error)) from error
                raise
            except (ConnectionError, ValueError) as error:
                raise Later(str(error)) from error
            for entry in (entry for entry in entries if entry["body"]):
                if self.keep(entry["address"], entry["body"]):
                    return True
                if self.record.tried[entry["address"]] == "another paper":
                    del self.record.tried[entry["address"]]  # what else the owner has open is nobody's business
        return False

    def run(self, given: list[str]) -> None:
        """Follows every route until the text is there."""
        steps: dict[Route, Callable[[], bool]] = {
            Route.GIVEN: lambda: self.given(given),
            Route.OPENALEX: lambda: self.first(self.openalex()),
            Route.SEMANTIC_SCHOLAR: lambda: self.first(self.semantic_scholar()),
            Route.ARXIV: lambda: self.first(self.arxiv()),
            Route.EUROPE_PMC: lambda: self.first(self.europe_pmc()),
            Route.LANDING_PAGES: lambda: self.first(self.landing_pages()),
            Route.WAYBACK: lambda: self.first(self.wayback()),
            Route.OTHER_VERSIONS: self.other_versions,
            Route.BROWSER: self.browser,
        }
        for route, step in steps.items():
            self.late = []
            try:
                got, end = step(), str(End.DONE)
                if self.late and not got:
                    raise Later("; ".join(self.late))
            except from_browser.NoSuchHost as reason:
                got, end = False, f"{End.DONE}: {reason}"
            except FAULTS as reason:
                got, end = False, f"{type(reason).__name__} {reason}"
                end = f"{End.DONE}: {CLOSED}, the last: {end}" if self.record.closed(route) else f"{End.CUT_SHORT}: {end}"
            self.record.routes[route] = end
            if got:
                return
        if self.loose and not unfinished(self.record.routes):
            self.write(*self.loose, Match.LOOSE)


def unfinished(routes: dict[str, str]) -> list[str]:
    """The routes of a record that did not come to their end."""
    return [route for route in Route if not routes.get(route, "").startswith(End.DONE)]


def for_a_person(record: Record) -> list[str]:
    """The addresses where a person with a browser or a library login can look."""
    return [url for url, answer in record.tried.items() if "web.archive.org" not in url and answer.startswith(("refused", "a page", UNREADABLE))]


def waiting(papers: Path) -> int:
    """Prints one list for a person: each paper without text whose search is finished, and where to open it; then the searches still to finish."""
    records = []
    for path in sorted(papers.glob(f"*/{RECORD}")):
        try:
            records.append(json.loads(path.read_text()))
        except ValueError:
            print(f"DAMAGED RECORD {path}: run the search of this paper again")
    missing = [record for record in records if not record["text"]]
    for record in missing:
        late = unfinished(record["routes"])
        print(f"{'SEARCH NOT FINISHED (' + ', '.join(late) + ')' if late else 'TO OPEN'}: {record['author']}, {record['title']}")
        if not late:
            print(*(f"  {url}" for url in for_a_person(Record(**record))), sep="\n")
    print(f"{len(missing)} of {len(records)} papers without text")
    return 1 if missing else 0


def main(argv: list[str] | None = None) -> int:
    """Runs one search and says how it ended."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("title", nargs="?")
    parser.add_argument("--waiting", type=Path, help="no search: list what only a person can open, for every paper under this folder")
    parser.add_argument("--author", help="surname of one author: tells other versions and wrong files apart")
    parser.add_argument("--out", type=Path, help="the paper's own folder under papers/")
    parser.add_argument("--doi", default="")
    parser.add_argument("--url", action="append", default=[], help="a copy already known, an address or a file of this machine; may be given more than once")
    parser.add_argument("--reject", action="append", default=[], help="an address whose file turned out to be another paper: not asked again")
    asked = parser.parse_args(argv)
    if asked.waiting:
        return waiting(asked.waiting)
    if not (asked.title and asked.author and asked.out):
        parser.error("a search needs the title, --author and --out")
    if slips := [copy for copy in asked.url if "://" not in copy and not Path(copy).is_file()]:
        parser.error(f"no such file: {', '.join(slips)}. --url takes an address or a file of this machine")
    if not shutil.which("pdftotext"):
        print("NOT STARTED: this machine has no pdftotext to read a PDF with; install poppler (poppler-utils)")
        return 2
    asked.out.mkdir(parents=True, exist_ok=True)
    path = asked.out / RECORD
    try:
        earlier = json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        earlier = {}
    record = Record(asked.title, asked.author, late_runs=earlier.get("late_runs", {}))
    record.tried = {url: answer for url, answer in earlier.get("tried", {}).items() if answer == REJECTED} | dict.fromkeys(asked.reject, REJECTED)
    here = next((text for text in sorted(asked.out.glob("*.txt")) if text.read_text(errors="ignore").strip()), None)
    if here:
        print(f"GOT {asked.out}: the text is in the folder already, {here.name}. For another copy take it out of there first.")
        if not earlier.get("text"):
            record.text, record.match = str(here), Match.ALREADY_HERE
            path.write_text(json.dumps(asdict(record), indent=1))
        return 0
    search = Search(record, asked.out)
    try:
        search.run([*asked.url, *([f"https://doi.org/{asked.doi}"] if asked.doi else [])])
    finally:
        path.write_text(json.dumps(asdict(record), indent=1))
    if record.text:
        print(f"GOT {asked.out}: {record.tried[record.text]} ({record.kind}, {record.match}) from {record.text}")
        return 0
    late = "; ".join(f"{route} {record.routes.get(route, '')}" for route in unfinished(record.routes))
    if late:
        print(f"NOT FINISHED {asked.out}: {late}. Run the same command again later.")
        return 2
    print(f"NO OPEN COPY {asked.out}, every route finished. A person with a browser or a library login can open one of these; then run this again (a file that is served "
        "from yet another address: from_browser.py with words of that address, then --url <the copied file>):", *for_a_person(record), sep="\n  ")
    return 1


if __name__ == "__main__":
    sys.exit(main())
