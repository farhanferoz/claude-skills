"""Keep a private library of authors' own writing: past papers by section, and samples of any other text of theirs.

Layout: <library>/authors/<slug>/author.toml, and beside it papers/index.toml (a [[paper]] row a paper) and
papers/<id>/source.fetched and prose.md. The settings file names the library and the usual author.

Commands (each takes --settings for another settings file):
  library.py init --library PATH --author "Ann Example" [--as-printed NAME ...] [--consent HOW] [--not-usual]
  library.py add --from FILE_OR_FOLDER --id ID --title T --year Y [--author SLUG]
      a paper's LaTeX, or a sample of writing: .md, .docx, .odt, .html, .rst, .org, or .txt for pasted paragraphs
  library.py add --arxiv ID [ID ...] [--pause SECONDS] [--author SLUG]
  library.py list [--author SLUG]

Needs the standard library and the pandoc program. Fetched archives are read in memory and never run.
"""

from __future__ import annotations

import argparse
import gzip
import http.client
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import time
import tomllib
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

DEFAULT_SETTINGS = Path.home() / ".config" / "research-paper" / "settings.toml"

# arXiv's addresses (its search API, its source download, and OAI-PMH, the one record that carries the licence).
API_URL = "https://export.arxiv.org/api/query"
SOURCE_URL = "https://export.arxiv.org/src/"
OAI_URL = "https://oaipmh.arxiv.org/oai"
USER_AGENT = "research-paper-library/1.0"
PAUSE_SECONDS = 15.0  # between two requests to arXiv
FETCH_TIMEOUT_SECONDS = 60  # a request that says nothing for this long counts as a server error
PANDOC_TIMEOUT_SECONDS = 30  # for one section of one paper

ATOM = "{http://www.w3.org/2005/Atom}"  # the XML namespace of the API's reply
TEX_SUFFIXES = (".tex", ".ltx")
PASTED = ".txt"  # plain paragraphs, an empty line between two of them
SAMPLE_FORMATS = {".md": "markdown", ".docx": "docx", ".odt": "odt", ".html": "html", ".rst": "rst", ".org": "org"}  # suffix: pandoc's name
SAMPLE_HEADING = "Sample"  # in place of the sections of a paper: a sample serves every kind of paragraph
GZIP_MAGIC = b"\x1f\x8b"  # first bytes of any gzip file, whatever its name
PDF_MAGIC = b"%PDF"  # first bytes of a PDF: what arXiv sends for a paper that has no LaTeX source
INDEX_HEADER = "# One [[paper]] row a paper, written by library.py.\n"

Fetch = Callable[[str], bytes]


class LibraryError(Exception):
    """A refusal or failure whose message names the remedy."""


@dataclass(frozen=True)
class Settings:
    """Where the library is, and whose papers are meant when no author is named."""

    library: Path
    author: str


@dataclass(frozen=True)
class Paper:
    """One row of an author's index; `place` is the author's place among the authors, from 1."""

    id: str
    title: str
    year: int
    source: str
    authors: tuple[str, ...] = ()
    place: int | None = None
    licence: str | None = None


def _read_toml(path: Path, remedy: str) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        msg = f"no file {path}; {remedy}"
        raise LibraryError(msg) from error
    except tomllib.TOMLDecodeError as error:
        msg = f"{path} is not valid TOML ({error}); correct it by hand"
        raise LibraryError(msg) from error


def load_settings(path: Path = DEFAULT_SETTINGS) -> Settings:
    """Read the settings file; refuse one that is missing or lacks `library` or `author`."""
    remedy = f'make it with: library.py init --library PATH --author "NAME" --settings {path}'
    data = _read_toml(path, remedy)
    for key in ("library", "author"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            msg = f"{path} has no `{key}`; add it, or move the file away and {remedy}"
            raise LibraryError(msg)
    return Settings(library=Path(data["library"]).expanduser(), author=data["author"])


def _slug(name: str) -> str:
    plain_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", plain_name.lower()).strip("-")
    if not slug:
        msg = f"no folder name can be made from {name!r}; give the name in Latin letters"
        raise LibraryError(msg)
    return slug


def _author_dir(settings: Settings, author: str | None) -> Path:
    slug = author or settings.author
    if slug != _slug(slug):
        msg = f"{slug!r} is not an author's folder name; give it as {_slug(slug)!r}"
        raise LibraryError(msg)
    return settings.library / "authors" / slug


def author_file(settings: Settings, author: str | None = None) -> dict:
    """Read an author's author.toml."""
    path = _author_dir(settings, author) / "author.toml"
    return _read_toml(path, "add the author with: library.py init (with --not-usual for a second author)")


def prose_files(settings: Settings, author: str | None = None) -> list[Path]:
    """List every prose.md of that author only, sorted."""
    return sorted((_author_dir(settings, author) / "papers").glob("*/prose.md"))


def _toml_value(value: str | int | date | Sequence[str]) -> str:
    if isinstance(value, date):
        return value.isoformat()
    # a JSON string, number or list of strings is also a TOML one, as long as non-ASCII is left unescaped
    return json.dumps(value, ensure_ascii=False)


def init_library(
    library: Path,
    name: str,
    *,
    as_printed: Sequence[str] = (),
    consent: str = "",
    usual: bool = True,
    settings_path: Path = DEFAULT_SETTINGS,
) -> Path:
    """Make the folders, author.toml and (for the usual author) the settings file; overwrite neither file."""
    wanted = Settings(library=library.expanduser().resolve(), author=_slug(name))
    write_settings = usual and not settings_path.exists()
    if usual and not write_settings and load_settings(settings_path) != wanted:
        msg = (
            f"{settings_path} already names another library or author; pass --not-usual to add an author and leave "
            "it as it is, give --settings another path, or edit the file by hand"
        )
        raise LibraryError(msg)
    folder = _author_dir(wanted, None)
    (folder / "papers").mkdir(parents=True, exist_ok=True)
    path = folder / "author.toml"
    if not path.exists():
        fields = {"name": name, "as_printed": list(as_printed), "consent": consent, "sound_most_like_them": []}
        lines = [f"{key} = {_toml_value(value)}\n" for key, value in fields.items()]
        path.write_text("# Private. Whose papers these are, and what the author allows.\n" + "".join(lines), "utf-8")
    if write_settings:
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        text = f"library = {_toml_value(str(wanted.library))}\nauthor = {_toml_value(wanted.author)}\n"
        settings_path.write_text(text, "utf-8")
    return path


def sources(raw: bytes) -> dict[str, str]:
    """Read the LaTeX files of a fetched source: a .tar.gz, or one gzipped file."""
    try:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
            return {
                m.name: tar.extractfile(m).read().decode("latin-1")
                for m in tar.getmembers()
                if m.isfile() and m.name.lower().endswith(TEX_SUFFIXES)
            }
    except tarfile.ReadError:
        return {"main.tex": gzip.decompress(raw).decode("latin-1")}


def main_text(files: dict[str, str]) -> str:
    """Take the longest file that begins a document, with the files it inputs put in place."""
    name = max(
        (n for n, s in files.items() if "\\begin{document}" in s),
        key=lambda n: len(files[n]),
        default=max(files, key=lambda n: len(files[n])),
    )
    by_stem = {Path(n).name.removesuffix(".tex"): s for n, s in files.items()}
    return re.sub(
        r"\\(?:input|include)\{([^}]+)\}",
        lambda m: by_stem.get(Path(m[1]).name.removesuffix(".tex"), ""),
        files[name],
    )


def clean(text: str) -> tuple[str, list[str]]:
    """Split a document into its body, with floats, maths, citations and references replaced, and its captions."""
    text = re.sub(r"(?<!\\)%.*", "", text)
    body = text.split("\\begin{document}", 1)[-1].split("\\end{document}")[0]
    body = body.split("\\begin{thebibliography}")[0]
    captions = re.findall(r"\\caption(?:\[[^\]]*\])?\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}", body)
    body = re.sub(r"\\begin\{(figure|table|center|tabular|picture)\*?\}.*?\\end\{\1\*?\}", " ", body, flags=re.DOTALL)
    environments = "equation|eqnarray|align|displaymath|gather|multline"
    body = re.sub(rf"\\begin\{{({environments})\*?\}}.*?\\end\{{\1\*?\}}", " EQUATION ", body, flags=re.DOTALL)
    body = re.sub(r"\\\[.*?\\\]|\$\$.*?\$\$", " EQUATION ", body, flags=re.DOTALL)
    body = re.sub(r"\\cite[a-z]*\*?(?:\[[^\]]*\])*\{[^}]*\}", "CITE", body)
    body = re.sub(r"\\(?:ref|eqref|label|pageref)\{[^}]*\}", lambda m: "" if "label" in m[0] else "REF", body)
    return body, captions


def plain(tex: str) -> str:
    """Turn LaTeX into plain text with pandoc; a piece pandoc cannot read gives no text."""
    done = subprocess.run(
        ["pandoc", "-f", "latex+raw_tex", "-t", "plain", "--wrap=none"],
        input=tex,
        capture_output=True,
        text=True,
        timeout=PANDOC_TIMEOUT_SECONDS,
        check=False,  # a failed piece is left out
    )
    return done.stdout if done.returncode == 0 else ""


def _require_pandoc() -> None:
    if shutil.which("pandoc") is None:
        msg = "the pandoc program is not installed; install it (https://pandoc.org/installing.html) and run again"
        raise LibraryError(msg)


def prose(raw: bytes) -> str:
    """Write the prose of a paper by section, abstract first and captions last, from its fetched source."""
    _require_pandoc()
    try:
        files = sources(raw)
        if not files:
            msg = "the source holds no .tex or .ltx file"
            raise LibraryError(msg)
        body, captions = clean(main_text(files))
        abstract = re.search(
            r"\\begin\{abstract\}(.*?)\\end\{abstract\}|\\abstract\{((?:[^{}]|\{[^{}]*\})*)\}", body, re.DOTALL
        )
        parts = re.split(r"\\(section|subsection|subsubsection)\*?(?:\[[^\]]*\])?\{((?:[^{}]|\{[^{}]*\})*)\}", body)
        sections = [("Abstract", plain(next(g for g in abstract.groups() if g)))] if abstract else []
        for title, content in zip(parts[2::3], parts[3::3]):
            sections.append((re.sub(r"\\[a-z]+\{?|\}", "", title).strip(), plain(content)))
        lines = []
        for title, content in sections:
            paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", content)]
            lines += [f"## {title}", ""] + [x for p in paragraphs if p for x in (p, "")]
        caption_text = [" ".join(plain(c).split()) for c in captions]
        lines += ["## Captions", ""] + [x for c in caption_text if c for x in (c, "")]
    except (OSError, EOFError, zlib.error, tarfile.TarError, subprocess.TimeoutExpired) as error:
        msg = f"the source cannot be read ({error}); give a .tex file, a folder of them, or a .tar.gz or .gz"
        raise LibraryError(msg) from error
    return "\n".join(lines) + "\n"


def sample_prose(path: Path) -> str:
    """Write a sample of the author's writing as plain paragraphs under one heading."""
    if path.suffix.lower() == PASTED:
        text = path.read_text(encoding="utf-8")
    else:
        _require_pandoc()
        command = ["pandoc", "-f", SAMPLE_FORMATS[path.suffix.lower()], "-t", "plain", "--wrap=none", str(path)]
        done = subprocess.run(command, capture_output=True, text=True, timeout=PANDOC_TIMEOUT_SECONDS, check=False)  # refused below
        if done.returncode != 0:
            msg = f"pandoc cannot read {path} ({done.stderr.strip()}); save it again, or paste its paragraphs into a .txt file"
            raise LibraryError(msg)
        text = done.stdout
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        msg = f"{path} holds no text; give a file with at least one paragraph of the author's own writing"
        raise LibraryError(msg)
    return "\n\n".join([f"## {SAMPLE_HEADING}", *paragraphs]) + "\n"


def _pack(path: Path) -> bytes:
    """Read the author's own file or folder into a form that `sources` reads."""
    if path.is_dir():
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
            for member in sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in TEX_SUFFIXES):
                tar.add(member, arcname=str(member.relative_to(path)))
        return buffer.getvalue()
    if not path.is_file():
        msg = f"no file or folder {path}; check the path given to --from"
        raise LibraryError(msg)
    raw = path.read_bytes()
    if path.suffix.lower() in TEX_SUFFIXES:
        return gzip.compress(raw)
    if raw.startswith(GZIP_MAGIC):
        return raw
    samples = ", ".join([*SAMPLE_FORMATS, PASTED])
    msg = (
        f"{path} is not a paper (a .tex file, a .tar.gz or .gz archive, a folder of .tex files) or a sample ({samples}); "
        f"for a PDF, copy its paragraphs into a {PASTED} file"
    )
    raise LibraryError(msg)


def _index(settings: Settings, author: str | None) -> list[dict]:
    path = _author_dir(settings, author) / "papers" / "index.toml"
    return _read_toml(path, "").get("paper", []) if path.exists() else []


def _require_consent(settings: Settings, author: str | None) -> dict:
    record = author_file(settings, author)
    consent = record.get("consent")
    if not isinstance(consent, str) or not consent.strip():
        path = _author_dir(settings, author) / "author.toml"
        msg = f"{path} records no consent; once the author has given it, write how in its `consent` line"
        raise LibraryError(msg)
    return record


def _folder_name(paper_id: str) -> str:
    """Name a paper's folder; an old arXiv id such as hep-ph/0101001 holds a slash."""
    name = paper_id.replace("/", "_")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
        msg = f"{paper_id!r} cannot be an id; use letters, digits, dots, hyphens and underscores"
        raise LibraryError(msg)
    return name


def _store(settings: Settings, author: str | None, paper: Paper, raw: bytes, text: str) -> None:
    papers = _author_dir(settings, author) / "papers"
    folder = papers / _folder_name(paper.id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "source.fetched").write_bytes(raw)
    (folder / "prose.md").write_text(text, encoding="utf-8")
    fields = {
        "id": paper.id,
        "title": paper.title,
        "year": paper.year,
        "authors": list(paper.authors) or None,
        "place": paper.place,
        "source": paper.source,
        "fetched": datetime.now().astimezone().date(),  # the local day
        "licence": paper.licence,
    }
    row = "".join(f"{key} = {_toml_value(value)}\n" for key, value in fields.items() if value is not None)
    index = papers / "index.toml"
    header = "" if index.exists() else INDEX_HEADER
    with index.open("a", encoding="utf-8") as handle:
        handle.write(f"{header}\n[[paper]]\n{row}")


def add_local(settings: Settings, path: Path, paper: Paper, author: str | None = None) -> bool:
    """Take in the author's own source; return False, changing nothing, when the id is there already."""
    _require_consent(settings, author)
    if any(row["id"] == paper.id for row in _index(settings, author)):
        return False
    path = path.expanduser()
    if path.is_file() and path.suffix.lower() in (*SAMPLE_FORMATS, PASTED):
        raw, text = path.read_bytes(), sample_prose(path)
    else:
        raw = _pack(path)
        text = prose(raw)  # before anything is written, so that an unreadable source leaves nothing behind
    _store(settings, author, paper, raw, text)
    return True


def fetch_url(url: str) -> bytes:
    """Make one request, never retried."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_SECONDS) as reply:
        return reply.read()


def _letters(name: str) -> str:
    decomposed = unicodedata.normalize("NFKD", name).casefold()
    return "".join(c for c in decomposed if c.isalnum())


def _place(authors: Sequence[str], record: dict) -> int:
    """Find the author among a paper's authors: by a name as printed, else by a surname only one of them has."""
    printed = {_letters(n) for n in [record["name"], *record.get("as_printed", [])]}
    found = [i for i, name in enumerate(authors, 1) if _letters(name) in printed]
    if not found:
        surname = _letters(record["name"].split()[-1])
        found = [i for i, name in enumerate(authors, 1) if _letters(name.split()[-1]) == surname]
    if len(found) != 1:
        msg = (
            f"cannot tell which of these authors is {record['name']}: {', '.join(authors)}; if the paper is theirs, "
            "add the name as printed there to `as_printed` in author.toml"
        )
        raise LibraryError(msg)
    return found[0]


def _bare_id(paper_id: str) -> str:
    """Drop the version from an arXiv id."""
    return re.sub(r"v\d+$", "", paper_id.strip())


def _entries(reply: bytes) -> dict[str, Paper]:
    """Read the papers in the search API's reply, by id."""
    papers = {}
    for entry in ET.fromstring(reply).iter(f"{ATOM}entry"):
        address = entry.findtext(f"{ATOM}id", "")
        published = entry.findtext(f"{ATOM}published", "")
        if "/abs/" not in address or not published:
            continue  # the API reports a bad id as an entry of its own
        paper_id = _bare_id(address.split("/abs/", 1)[1])
        papers[paper_id] = Paper(
            id=paper_id,
            title=" ".join(entry.findtext(f"{ATOM}title", "").split()),
            year=int(published[:4]),
            source="arXiv",
            authors=tuple(" ".join(a.findtext(f"{ATOM}name", "").split()) for a in entry.iter(f"{ATOM}author")),
        )
    return papers


def _licence(reply: bytes) -> str | None:
    found = (e.text for e in ET.fromstring(reply).iter() if e.tag.rsplit("}", 1)[-1] == "license")
    return next(found, None)


def add_arxiv(
    settings: Settings,
    ids: Sequence[str],
    author: str | None = None,
    *,
    pause: float = PAUSE_SECONDS,
    fetch: Fetch = fetch_url,
    report: Callable[[str], None] = print,
) -> None:
    """Take papers from arXiv, each once, stopping at the server's first refusal or error."""
    record = _require_consent(settings, author)
    _require_pandoc()
    there = {row["id"] for row in _index(settings, author)}
    todo = []
    for paper_id in dict.fromkeys(_bare_id(i) for i in ids):
        _folder_name(paper_id)
        if paper_id in there:
            report(f"{paper_id}: in the library already, skipped")
        else:
            todo.append(paper_id)
    if not todo:
        return
    requests = 0

    def paced(url: str) -> bytes:
        nonlocal requests
        if requests:
            time.sleep(pause)
        requests += 1
        return fetch(url)

    undone = list(todo)
    no_source = []
    try:
        query = urllib.parse.urlencode({"id_list": ",".join(todo), "max_results": len(todo)}, safe=",/")
        found = _entries(paced(f"{API_URL}?{query}"))
        unknown = [i for i in todo if i not in found]
        if unknown:
            msg = f"arXiv has no paper {', '.join(unknown)}; correct the ids (nothing was taken in)"
            raise LibraryError(msg)
        # every name is checked before any source is fetched
        rows = [(found[i], _place(found[i].authors, record)) for i in todo]
        for paper, place in rows:
            query = urllib.parse.urlencode(
                {"verb": "GetRecord", "identifier": f"oai:arXiv.org:{paper.id}", "metadataPrefix": "arXiv"},
                safe=":/",
            )
            licence = _licence(paced(f"{OAI_URL}?{query}"))
            raw = paced(SOURCE_URL + paper.id)
            if raw.startswith(PDF_MAGIC):
                no_source.append(paper.id)
            else:
                _store(settings, author, Paper(**{**vars(paper), "place": place, "licence": licence}), raw, prose(raw))
                report(f"{paper.id}: taken in")
            undone.remove(paper.id)
    except (OSError, http.client.HTTPException, ET.ParseError) as error:
        msg = f"arXiv refused or failed ({error}); stopped. Not done: {', '.join(undone)}. Run these again later"
        raise LibraryError(msg) from error
    except LibraryError as error:
        msg = f"{error}. Not done: {', '.join(undone)}"
        raise LibraryError(msg) from error
    if no_source:
        msg = f"arXiv has only a PDF for {', '.join(no_source)}; add the author's own source with --from"
        raise LibraryError(msg)


def list_lines(settings: Settings, author: str | None = None) -> list[str]:
    """Describe each paper in a line: id, year, place, words of prose, title."""
    author_file(settings, author)
    papers = _author_dir(settings, author) / "papers"
    lines = []
    for row in _index(settings, author):
        path = papers / _folder_name(row["id"]) / "prose.md"
        words = len(path.read_text(encoding="utf-8").split()) if path.exists() else 0
        lines.append(f"{row['id']}  {row['year']}  place {row.get('place', '-')}  {words} words  {row['title']}")
    return lines


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--settings", type=Path, default=DEFAULT_SETTINGS, help="settings file")
    parser = argparse.ArgumentParser(description="Keep a private library of authors' past papers.")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", parents=[common], help="make the library, or add an author")
    init.add_argument("--library", type=Path, required=True)
    init.add_argument("--author", required=True, help="the author's full name")
    init.add_argument("--as-printed", nargs="+", default=[], help="the name as papers print it")
    init.add_argument("--consent", default="", help="the author's consent, or how it was given")
    init.add_argument("--not-usual", action="store_true", help="leave the settings file as it is")

    add = commands.add_parser("add", parents=[common], help="take papers in, each once")
    origin = add.add_mutually_exclusive_group(required=True)
    origin.add_argument("--from", dest="path", type=Path, help="a paper's LaTeX, or a sample of writing (.md, .docx, .txt, ...)")
    origin.add_argument("--arxiv", nargs="+", metavar="ID")
    add.add_argument("--id")
    add.add_argument("--title")
    add.add_argument("--year", type=int)
    add.add_argument("--pause", type=float, default=PAUSE_SECONDS, help="seconds between requests")
    add.add_argument("--author", help="the author's folder name, when not the usual one")

    listing = commands.add_parser("list", parents=[common], help="one line a paper")
    listing.add_argument("--author")
    return parser


def _run(args: argparse.Namespace) -> None:
    if args.command == "init":
        path = init_library(
            args.library,
            args.author,
            as_printed=args.as_printed,
            consent=args.consent,
            usual=not args.not_usual,
            settings_path=args.settings,
        )
        print(f"author file: {path}")
        return
    settings = load_settings(args.settings)
    if args.command == "list":
        print("\n".join(list_lines(settings, args.author)))
    elif args.arxiv:
        add_arxiv(settings, args.arxiv, args.author, pause=args.pause)
    else:
        if not (args.id and args.title and args.year):
            msg = "--from needs --id, --title and --year"
            raise LibraryError(msg)
        paper = Paper(id=args.id, title=args.title, year=args.year, source="author's own file")
        taken = add_local(settings, args.path, paper, args.author)
        print(f"{args.id}: {'taken in' if taken else 'in the library already, skipped'}")


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command; a refusal is printed and gives exit status 1."""
    try:
        _run(_parser().parse_args(argv))
    except LibraryError as error:
        print(f"library.py: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
