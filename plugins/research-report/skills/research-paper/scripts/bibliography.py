"""Each entry of a bibliography against what Crossref, arXiv and OpenAlex say of the same work."""

from __future__ import annotations

import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

Fetch = Callable[[str, str], bytes]  # (address, Accept header) -> body

ATOM = "{http://www.w3.org/2005/Atom}"  # the namespace of arXiv's answers
ARXIV_ID = re.compile(r"(?:arxiv[:\s]*|arxiv\.org/(?:abs|pdf)/)?(\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?", re.IGNORECASE)
SHORTEST_TITLE = 15  # letters; a shorter title inside a longer one says nothing about its being the same work
WAIT_SECONDS = 30


class Verdict(StrEnum):
    AGREES = "agrees"
    REFUSED = "refused"
    NOT_CHECKED = "could not check"


@dataclass(frozen=True)
class Entry:
    key: str
    fields: dict[str, str]


@dataclass(frozen=True)
class Work:
    """A work as a service knows it. `preprint`: its year is the first one, and the paper may be dated later."""

    where: str
    title: str
    surnames: tuple[str, ...]
    years: tuple[int, ...]
    preprint: bool


@dataclass(frozen=True)
class Finding:
    key: str
    verdict: Verdict
    why: str


def fetch(address: str, accept: str) -> bytes:
    request = urllib.request.Request(address, headers={"User-Agent": "bibliography-check/1.0", "Accept": accept})
    with urllib.request.urlopen(request, timeout=WAIT_SECONDS) as answer:
        return answer.read()


def entries(bib: str) -> list[Entry]:
    """The entries of a BibTeX file; @string, @comment and @preamble are passed over."""
    found = []
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s}]+)\s*,", bib):
        if m[1].lower() not in {"string", "comment", "preamble"}:
            found.append(Entry(m[2], _fields(bib, m.end())))
    return found


def _fields(bib: str, at: int) -> dict[str, str]:
    fields = {}
    while m := re.compile(r"[\s,]*([\w-]+)\s*=\s*").match(bib, at):
        value, at = _value(bib, m.end())
        fields[m[1].lower()] = " ".join(value.split())
    return fields


def _value(bib: str, at: int) -> tuple[str, int]:
    if bib[at] not in '{"':
        m = re.compile(r"[^,}\s]*").match(bib, at)
        return m[0], m.end()
    quoted, depth = bib[at] == '"', 0
    for i in range(at + 1, len(bib)):
        if depth == 0 and bib[i] == ('"' if quoted else "}"):
            return bib[at + 1 : i], i + 1
        depth += {"{": 1, "}": -1}.get(bib[i], 0)
    msg = f"a field of the bibliography is not closed: {bib[at : at + 60]!r}. Close its brace or quote."
    raise ValueError(msg)


def letters(text: str) -> str:
    """Lower-case letters and digits only, accents and LaTeX marks gone, so that two spellings of a name or title agree."""
    text = re.sub(r"\\[a-zA-Z]+\s*|\\.", "", text)
    text = unicodedata.normalize("NFKD", text.replace("ø", "o").replace("ł", "l").replace("ß", "ss"))
    return "".join(c for c in text.lower() if c.isalnum())


def surnames(author_field: str) -> tuple[str, ...]:
    names = [n.strip() for n in re.split(r"\s+and\s+", author_field) if n.strip() and n.strip().lower() != "others"]
    return tuple(letters(n.split(",")[0] if "," in n else n.split()[-1]) for n in names)


def check(bib: str, get: Fetch = fetch) -> list[Finding]:
    """One finding an entry. arXiv is asked once, for all its entries together."""
    listed = entries(bib)
    ids = {e.key: i for e in listed if (i := _arxiv_id(e))}
    try:
        preprints = _arxiv(sorted(set(ids.values())), get) if ids else {}
        arxiv_error = ""
    except (OSError, ElementTree.ParseError) as error:
        preprints, arxiv_error = {}, f"arXiv: {error}"
    return [_finding(e, ids.get(e.key), preprints, arxiv_error, get) for e in listed]


def _finding(entry: Entry, arxiv_id: str | None, preprints: dict[str, Work], arxiv_error: str, get: Fetch) -> Finding:
    works, problems, unread = [], [], []
    if doi := _doi(entry):
        try:
            works.append(_crossref(doi, get))
        except urllib.error.HTTPError as error:
            # Crossref does not hold every DOI (arXiv's and data sets' are DataCite's), so a 404 is no proof of a false one
            unread.append(f"Crossref on {doi}: {error.code}")
        except (OSError, ValueError, KeyError) as error:
            unread.append(f"Crossref on {doi}: {error}")
    if arxiv_id and arxiv_id in preprints:
        works.append(preprints[arxiv_id])
    elif arxiv_id:
        (unread if arxiv_error else problems).append(arxiv_error or f"arXiv has no {arxiv_id}")
    if not works and not problems:
        try:
            works = _openalex(entry, get)
        except (OSError, ValueError, KeyError) as error:
            unread.append(f"OpenAlex: {error}")
    problems += [p for w in works for p in disagreements(entry, w)]
    if problems:
        return Finding(entry.key, Verdict.REFUSED, "; ".join(problems))
    if works:
        return Finding(entry.key, Verdict.AGREES, ", ".join(w.where for w in works))
    return Finding(entry.key, Verdict.NOT_CHECKED, "; ".join(unread) or "no DOI, no arXiv number, and OpenAlex has no work of this title")


def disagreements(entry: Entry, work: Work) -> list[str]:
    """Where the entry's title, authors or year are not the ones of the work its identifier names."""
    found = []
    ours, theirs = letters(entry.fields.get("title", "")), letters(work.title)
    if not _same_title(ours, theirs):
        found.append(f"{work.where} is “{work.title}”, the entry says “{entry.fields.get('title', '')}”")
    strangers = [s for s in surnames(entry.fields.get("author", "")) if not any(s in t or t in s for t in work.surnames if t)]
    if strangers and work.surnames:
        found.append(f"not among the authors of {work.where}: {', '.join(strangers)}")
    year = re.search(r"\d{4}", entry.fields.get("year", entry.fields.get("date", "")))
    if year and work.years:
        off = int(year[0]) - min(work.years) if work.preprint else min(abs(int(year[0]) - y) for y in work.years)
        if off < 0 or (not work.preprint and off > 1):  # one year apart: online in December, printed in January
            found.append(f"the year is {year[0]}, {work.where} has {', '.join(map(str, sorted(set(work.years))))}")
    return found


def _same_title(ours: str, theirs: str) -> bool:
    short, long = sorted((ours, theirs), key=len)
    return ours == theirs or (len(short) >= SHORTEST_TITLE and short in long)  # one may lack the subtitle


def _doi(entry: Entry) -> str | None:
    m = re.search(r"10\.\d{4,9}/\S+", entry.fields.get("doi", "") or entry.fields.get("url", ""))
    return m[0].rstrip(".,}") if m and "arxiv" not in m[0].lower() else None


def _arxiv_id(entry: Entry) -> str | None:
    if "eprint" in entry.fields and (m := ARXIV_ID.fullmatch(entry.fields["eprint"])):
        return m[1]
    everything = " ".join(entry.fields.get(f, "") for f in ("doi", "journal", "url", "note", "howpublished", "volume"))
    m = re.search(rf"arxiv\W{{0,3}}(?:org/)?(?:abs/|pdf/|preprint\s*)?\W*{ARXIV_ID.pattern}", everything, re.IGNORECASE)
    return m[1] if m else None


def _crossref(doi: str, get: Fetch) -> Work:
    said = json.loads(get(f"https://api.crossref.org/works/{urllib.parse.quote(doi)}", "application/json"))["message"]
    dates = (said.get(k, {}).get("date-parts", [[None]])[0][0] for k in ("issued", "published-print", "published-online"))
    names = tuple(letters(a.get("family") or a.get("name", "")) for a in said.get("author", []))
    title = ": ".join([*said.get("title", [""])[:1], *said.get("subtitle", [])[:1]])
    return Work(f"doi:{doi}", title, names, tuple(d for d in dates if d), preprint=False)


def _arxiv(ids: list[str], get: Fetch) -> dict[str, Work]:
    query = urllib.parse.urlencode({"id_list": ",".join(ids), "max_results": len(ids)})
    feed = ElementTree.fromstring(get(f"https://export.arxiv.org/api/query?{query}", "application/atom+xml"))
    works = {}
    for entry in feed.iter(f"{ATOM}entry"):
        m = ARXIV_ID.search(entry.findtext(f"{ATOM}id", ""))
        if m and entry.findtext(f"{ATOM}published"):
            names = tuple(letters(a.findtext(f"{ATOM}name", "").split()[-1]) for a in entry.iter(f"{ATOM}author"))
            title, year = " ".join(entry.findtext(f"{ATOM}title", "").split()), int(entry.findtext(f"{ATOM}published", "")[:4])
            works[m[1]] = Work(f"arXiv:{m[1]}", title, names, (year,), preprint=True)
    return works


def _openalex(entry: Entry, get: Fetch) -> list[Work]:
    """The works OpenAlex holds under the entry's own title: all of them, or the one that agrees."""
    title = re.sub(r"[{}]|\\[a-zA-Z]+", "", entry.fields.get("title", ""))
    words = " ".join(re.findall(r"\w+", title))  # its filter reads commas and colons as syntax
    if not words:
        return []
    query = urllib.parse.urlencode({"filter": f"title.search:{words}", "per-page": 10, "select": "title,authorships,publication_year"})
    found = json.loads(get(f"https://api.openalex.org/works?{query}", "application/json"))["results"]
    works = [
        Work("OpenAlex", w["title"], tuple(letters(a["author"]["display_name"].split()[-1]) for a in w["authorships"]), (w["publication_year"],), False)
        for w in found
        if w["title"] and letters(w["title"]) == letters(title)
    ]
    return next(([w] for w in works if not disagreements(entry, w)), works[:1])


def bibtex(identifier: str, get: Fetch = fetch) -> str:
    """The entry of a work, as arXiv or the DOI's own registry writes it."""
    if m := ARXIV_ID.fullmatch(identifier.strip()):
        return get(f"https://arxiv.org/bibtex/{m[1]}", "text/plain").decode()
    if m := re.search(r"10\.\d{4,9}/\S+", identifier):
        return get(f"https://doi.org/{m[0]}", "application/x-bibtex").decode().strip()
    msg = f"{identifier!r} is neither a DOI nor an arXiv number. Find one of the two; an entry is never typed from memory."
    raise ValueError(msg)
