"""Build a screen's candidate list from a scholarly database: keyword searches and snowballing, one table on disk.

Usage:
  python3 -I candidates.py search "<query>" --out candidates.md [--source s2|openalex] [--limit 40]
  python3 -I candidates.py snowball <paper id> --out candidates.md [--source s2|openalex] [--direction backward|forward|both] [--limit 200]

Paper ids: Semantic Scholar takes its own id or a prefixed one (arXiv:1701.06538, DOI:10.1145/2601248.2601268);
OpenAlex takes a work id (W2098949458) or doi:<doi> (an arXiv paper is doi:10.48550/arXiv.<id>).
Rows are appended to the markdown table at --out; a paper already in it (same id, or same title) is skipped, so
searches, snowball rounds and both sources accumulate in one table. Rows keep the database's relevance order: citation
counts are shown, never used to sort. The columns "relevance" and "dropped because" are filled by hand at the
title-and-abstract pass.
Keys: none needed. Semantic Scholar's keyless pool is shared by every user and can answer 429 for minutes; a
personal key in S2_API_KEY fixes that. OpenAlex without a key has a small free daily budget per network address
(about 100 searches); a personal key goes in OPENALEX_API_KEY.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol

RATE_LIMITED = 429  # HTTP status for a busy pool or a used-up budget (Semantic Scholar tutorial, checked 8 Dec 2026)
SERVER_ERROR = 500  # 5xx: a server-side problem, also worth a wait and a retry
DEFAULT_RETRIES = 5
DEFAULT_BACKOFF_S = 5.0  # first wait, doubled each retry: the schedule of the `semanticscholar` client library
MAX_WAIT_S = 60.0  # longest single wait, as that library
REQUEST_TIMEOUT_S = 60.0
PACE_S = 1.0  # pause before each request: a Semantic Scholar key's introductory rate is 1 request per second (product page, 8 Dec 2026)
HEADER = "| id | title | year | venue | citations | open PDF | found by | relevance | dropped because |\n|---|---|---|---|---|---|---|---|---|\n"
CELL_SEPARATOR = " | "  # rows are written with this between cells; a pipe inside a cell is escaped (file-format fact)

Fetch = Callable[[str, dict[str, str]], dict]


class Direction(StrEnum):
    """Snowballing direction: the paper's reference list, the papers citing it, or both."""

    BACKWARD = "backward"
    FORWARD = "forward"
    BOTH = "both"


class SourceName(StrEnum):
    """Scholarly databases the script can query."""

    SEMANTIC_SCHOLAR = "s2"
    OPENALEX = "openalex"


@dataclass(frozen=True)
class Candidate:
    """One row of the candidate table."""

    paper_id: str
    title: str
    year: int | None
    venue: str
    citations: int | None
    pdf: str
    found_by: str

    def row(self) -> str:
        """The markdown table row, pipes in text escaped."""
        cells = [self.paper_id, self.title, self.year, self.venue, self.citations, self.pdf, self.found_by, "", ""]
        return "| " + CELL_SEPARATOR.join("" if c is None else str(c).replace("|", "\\|") for c in cells) + " |\n"


def title_key(title: str) -> str:
    """Letters and digits of a title, lower case: the same paper from two databases gets the same key."""
    return "".join(ch for ch in unicodedata.normalize("NFKC", title.replace("\\|", "|")).lower() if ch.isalnum())


def http_fetch(url: str, headers: dict[str, str], retries: int = DEFAULT_RETRIES, backoff_s: float = DEFAULT_BACKOFF_S) -> dict:
    """GET a JSON URL; wait and retry while the pool is busy or the server fails, then stop with the remedy."""
    time.sleep(PACE_S)  # every request paced, so a run of pages stays inside the allowed rate
    where = url.split("?", maxsplit=1)[0]  # never the query: it may carry a personal key
    attempt = 0
    while True:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=REQUEST_TIMEOUT_S) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code != RATE_LIMITED and error.code < SERVER_ERROR:
                raise SystemExit(f"HTTP {error.code} for {where}: {error.read()[:300]!r}; check the paper id or query") from error
            failure: Exception = error
            reason = f"HTTP {error.code}; 429 = pool busy or daily budget used"
        except (urllib.error.URLError, TimeoutError) as error:
            failure, reason = error, f"network error: {type(error).__name__}"
        if attempt == retries:
            raise SystemExit(
                f"refused {retries + 1} times (last: {reason}) for {where}: rerun later (finished rows stay in the table), "
                "try the other --source, or set a personal key (S2_API_KEY or OPENALEX_API_KEY)"
            ) from failure
        time.sleep(min(backoff_s * 2**attempt, MAX_WAIT_S))
        attempt += 1


class Source(Protocol):
    """A scholarly database: keyword search and one snowballing step."""

    def search(self, query: str, limit: int, fetch: Fetch) -> Iterator[Candidate]:
        """Keyword search results, in the database's relevance order."""
        ...

    def snowball(self, paper_id: str, direction: Direction, limit: int, fetch: Fetch) -> Iterator[Candidate]:
        """References (backward), citing papers (forward), or both, of one paper."""
        ...


class SemanticScholar:
    """Semantic Scholar Graph API (checked 8 Dec 2026)."""

    api = "https://api.semanticscholar.org/graph/v1"
    fields = "title,year,venue,citationCount,externalIds,openAccessPdf"
    page_size = 100

    def __init__(self) -> None:
        """Read a personal key from S2_API_KEY, if set."""
        self.headers = {"x-api-key": os.environ["S2_API_KEY"]} if os.environ.get("S2_API_KEY") else {}

    @staticmethod
    def candidate(paper: dict, found_by: str) -> Candidate:
        """Read one paper record."""
        ids = paper.get("externalIds") or {}
        pdf = (paper.get("openAccessPdf") or {}).get("url") or (f"https://arxiv.org/pdf/{ids['ArXiv']}" if ids.get("ArXiv") else "")
        return Candidate(paper.get("paperId") or "", paper.get("title") or "", paper.get("year"), paper.get("venue") or "", paper.get("citationCount"), pdf, found_by)

    def search(self, query: str, limit: int, fetch: Fetch) -> Iterator[Candidate]:
        """Keyword search results, in the database's relevance order."""
        for offset in range(0, limit, self.page_size):
            params = urllib.parse.urlencode({"query": query, "fields": self.fields, "offset": offset, "limit": min(self.page_size, limit - offset)})
            page = fetch(f"{self.api}/paper/search?{params}", self.headers)
            yield from (self.candidate(p, f's2 search "{query}"') for p in page.get("data") or [])
            if page.get("next") is None:
                return

    def snowball(self, paper_id: str, direction: Direction, limit: int, fetch: Fetch) -> Iterator[Candidate]:
        """References (backward), citing papers (forward), or both, of one paper."""
        steps = {Direction.BACKWARD: [("references", "citedPaper")], Direction.FORWARD: [("citations", "citingPaper")]}
        steps[Direction.BOTH] = steps[Direction.BACKWARD] + steps[Direction.FORWARD]
        for endpoint, key in steps[direction]:
            for offset in range(0, limit, self.page_size):
                params = urllib.parse.urlencode({"fields": self.fields, "offset": offset, "limit": min(self.page_size, limit - offset)})
                page = fetch(f"{self.api}/paper/{urllib.parse.quote(paper_id, safe=':')}/{endpoint}?{params}", self.headers)
                yield from (self.candidate(item[key], f"s2 {endpoint} of {paper_id}") for item in page.get("data") or [] if (item.get(key) or {}).get("paperId"))
                if page.get("next") is None:
                    break


class OpenAlex:
    """OpenAlex works API (checked 8 Dec 2026: search in relevance order; filter cites: is forward, cited_by: backward)."""

    api = "https://api.openalex.org"
    select = "id,display_name,publication_year,cited_by_count,primary_location,open_access"
    page_size = 200  # the API's largest page

    def __init__(self) -> None:
        """Read a personal key from OPENALEX_API_KEY, if set."""
        self.key = {"api_key": os.environ["OPENALEX_API_KEY"]} if os.environ.get("OPENALEX_API_KEY") else {}

    @staticmethod
    def candidate(work: dict, found_by: str) -> Candidate:
        """Read one work record."""
        location = work.get("primary_location") or {}
        venue = (location.get("source") or {}).get("display_name") or ""
        pdf = (work.get("open_access") or {}).get("oa_url") or location.get("pdf_url") or ""
        return Candidate((work.get("id") or "").rsplit("/", 1)[-1], work.get("display_name") or "", work.get("publication_year"), venue, work.get("cited_by_count"), pdf, found_by)

    def pages(self, params: dict[str, str], limit: int, found_by: str, fetch: Fetch) -> Iterator[Candidate]:
        """Pages of /works until the limit or the last page; every page the same size, so page numbers stay aligned."""
        for start in range(0, limit, self.page_size):
            query = urllib.parse.urlencode({**params, "select": self.select, "per-page": self.page_size, "page": start // self.page_size + 1, **self.key})
            results = fetch(f"{self.api}/works?{query}", {}).get("results") or []
            yield from (self.candidate(w, found_by) for w in results[: limit - start])
            if len(results) < self.page_size:
                return

    def search(self, query: str, limit: int, fetch: Fetch) -> Iterator[Candidate]:
        """Keyword search results, in the database's relevance order."""
        yield from self.pages({"search": query}, limit, f'openalex search "{query}"', fetch)

    def snowball(self, paper_id: str, direction: Direction, limit: int, fetch: Fetch) -> Iterator[Candidate]:
        """References (backward), citing papers (forward), or both, of one paper."""
        work = fetch(f"{self.api}/works/{urllib.parse.quote(paper_id, safe=':/')}?{urllib.parse.urlencode({'select': 'id', **self.key})}", {})
        work_id = (work.get("id") or "").rsplit("/", 1)[-1]
        steps = {Direction.BACKWARD: [("cited_by", "references")], Direction.FORWARD: [("cites", "citations")]}
        steps[Direction.BOTH] = steps[Direction.BACKWARD] + steps[Direction.FORWARD]
        for filter_name, label in steps[direction]:
            yield from self.pages({"filter": f"{filter_name}:{work_id}"}, limit, f"openalex {label} of {paper_id}", fetch)


SOURCES: dict[SourceName, Callable[[], Source]] = {SourceName.SEMANTIC_SCHOLAR: SemanticScholar, SourceName.OPENALEX: OpenAlex}


def known_keys(table: Path) -> set[str]:
    """Ids and title keys already in the table."""
    if not table.exists():
        return set()
    keys = set()
    for line in table.read_text().splitlines():
        cells = line.removeprefix("| ").split(CELL_SEPARATOR)
        if line.startswith("| ") and not line.startswith(HEADER[: HEADER.index(CELL_SEPARATOR)]) and len(cells) > 1:
            keys |= {cells[0].strip(), title_key(cells[1])} - {""}
    return keys


def append(table: Path, candidates: Iterator[Candidate]) -> tuple[int, int]:
    """Append new candidates to the table; return (added, already there)."""
    seen = known_keys(table)
    added = skipped = 0
    with table.open("a") as out:
        if table.stat().st_size == 0:
            out.write(HEADER)
        for c in candidates:
            keys = {c.paper_id, title_key(c.title)} - {""}  # an empty id or title matches nothing
            if keys & seen:
                skipped += 1
                continue
            seen |= keys
            out.write(c.row())
            out.flush()  # a stop on a refused request keeps every row fetched so far
            added += 1
    return added, skipped


def main(argv: list[str] | None = None, fetch: Fetch = http_fetch) -> int:
    """Parse the command line, fetch, append; print the counts."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("search", help="keyword search")
    s.add_argument("query")
    s.add_argument("--limit", type=int, default=40)
    b = sub.add_parser("snowball", help="references and/or citations of one paper")
    b.add_argument("paper_id")
    b.add_argument("--direction", type=Direction, choices=list(Direction), default=Direction.BOTH)
    b.add_argument("--limit", type=int, default=200, help="most rows per direction")
    for p in (s, b):
        p.add_argument("--out", type=Path, required=True, help="the screen's candidates.md")
        p.add_argument("--source", type=SourceName, choices=list(SourceName), default=SourceName.SEMANTIC_SCHOLAR)
    args = parser.parse_args(argv)
    source = SOURCES[args.source]()
    rows = source.search(args.query, args.limit, fetch) if args.command == "search" else source.snowball(args.paper_id, args.direction, args.limit, fetch)
    added, skipped = append(args.out, rows)
    print(f"{args.out}: {added} new candidates, {skipped} already listed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
