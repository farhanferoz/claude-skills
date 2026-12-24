import tomllib
import urllib.error
from pathlib import Path

import pytest

import library

MAIN = r"""\documentclass{article}
\begin{document}
\begin{abstract}We study a lamp.\end{abstract}
\section{Introduction}
Lamps were described before \cite{a}. \input{method}
\end{document}
"""
METHOD = r"""\section{Method of the lamp}
We switch it on.
\begin{equation} x = 1 \end{equation}
"""


def make_author(tmp_path: Path, name: str = "Ann Example", consent: str = "given by mail", usual: bool = True) -> library.Settings:
    path = tmp_path / "settings.toml"
    library.init_library(tmp_path / "lib", name, consent=consent, usual=usual, settings_path=path)
    return library.load_settings(path)


@pytest.fixture
def source(tmp_path: Path) -> Path:
    folder = tmp_path / "tex"
    folder.mkdir()
    (folder / "main.tex").write_text(MAIN)
    (folder / "method.tex").write_text(METHOD)
    return folder


def paper(paper_id: str) -> library.Paper:
    return library.Paper(id=paper_id, title='A "lamp" \\ étude', year=2020, source="author's own file")


def index_of(settings: library.Settings) -> Path:
    return settings.library / "authors" / settings.author / "papers" / "index.toml"


def test_add_refuses_an_author_without_consent(tmp_path: Path, source: Path) -> None:
    settings = make_author(tmp_path, consent="  ")
    with pytest.raises(library.LibraryError, match="consent"):
        library.add_local(settings, source, paper("p1"))
    assert not library.prose_files(settings)


def test_prose_keeps_sections_and_replaces_citations_and_equations(tmp_path: Path, source: Path) -> None:
    settings = make_author(tmp_path)
    library.add_local(settings, source, paper("p1"))
    (prose,) = library.prose_files(settings)
    text = prose.read_text()
    for expected in ("## Abstract", "We study a lamp.", "## Introduction", "## Method of the lamp", "We switch it on."):
        assert expected in text
    assert "before CITE." in text and "EQUATION" in text and "x = 1" not in text
    (row,) = tomllib.loads(index_of(settings).read_text())["paper"]
    assert row["title"] == paper("p1").title


def test_second_add_of_an_id_is_skipped(tmp_path: Path, source: Path) -> None:
    settings = make_author(tmp_path)
    assert library.add_local(settings, source, paper("p1"))
    before = index_of(settings).read_bytes()
    assert not library.add_local(settings, source, paper("p1"))
    assert index_of(settings).read_bytes() == before


def test_prose_files_never_returns_another_authors(tmp_path: Path, source: Path) -> None:
    settings = make_author(tmp_path)
    make_author(tmp_path, "Bob Other", usual=False)
    library.add_local(settings, source, paper("p1"))
    library.add_local(settings, source, paper("p2"), "bob-other")
    assert [p.parent.name for p in library.prose_files(settings)] == ["p1"]
    assert [p.parent.name for p in library.prose_files(settings, "bob-other")] == ["p2"]


def test_init_never_overwrites(tmp_path: Path) -> None:
    settings = make_author(tmp_path)
    author = settings.library / "authors" / "ann-example" / "author.toml"
    before = author.read_bytes(), (tmp_path / "settings.toml").read_bytes()
    make_author(tmp_path, consent="another")
    with pytest.raises(library.LibraryError, match="--not-usual"):
        make_author(tmp_path, "Bob Other")
    assert (author.read_bytes(), (tmp_path / "settings.toml").read_bytes()) == before
    assert not (settings.library / "authors" / "bob-other").exists()


def test_arxiv_stops_at_the_first_refusal(tmp_path: Path) -> None:
    settings = make_author(tmp_path)
    ids = ["2001.00001", "2001.00002", "2001.00003"]
    entries = "".join(
        f"<entry><id>http://arxiv.org/abs/{i}v2</id><published>2020-01-01T00:00:00Z</published>"
        "<title>Lamps</title><author><name>B. Other</name></author><author><name>A. Example</name></author></entry>"
        for i in ids
    )
    asked = []

    def fetch(url: str) -> bytes:
        asked.append(url)
        if url.startswith(library.API_URL):
            return f'<feed xmlns="http://www.w3.org/2005/Atom">{entries}</feed>'.encode()
        if url.startswith(library.OAI_URL):
            return b'<r xmlns="http://arxiv.org/OAI/arXiv/"><license>http://example.org/by</license></r>'
        if url.endswith(ids[1]):
            raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)
        return library.gzip.compress(MAIN.encode())

    with pytest.raises(library.LibraryError, match=f"Not done: {ids[1]}, {ids[2]}"):
        library.add_arxiv(settings, ids, pause=0, fetch=fetch)
    assert not any(ids[2] in url for url in asked[1:])
    (row,) = tomllib.loads(index_of(settings).read_text())["paper"]
    assert (row["id"], row["place"], row["licence"]) == (ids[0], 2, "http://example.org/by")


def test_a_snippet_is_taken_in_and_a_file_nobody_can_read_leaves_nothing(tmp_path: Path) -> None:
    settings = make_author(tmp_path)
    pasted, report, scan = tmp_path / "mail.txt", tmp_path / "report.md", tmp_path / "scan.pdf"
    pasted.write_text("We looked at\nthe lamp.\n\nIt was on.\n")
    report.write_text("# Lamps\n\nWe *switched* it off.\n")
    scan.write_bytes(b"%PDF-1.7")
    library.add_local(settings, pasted, paper("mail"))
    library.add_local(settings, report, paper("report"))
    with pytest.raises(library.LibraryError, match="copy its paragraphs into a .txt"):
        library.add_local(settings, scan, paper("scan"))
    texts = [path.read_text() for path in library.prose_files(settings)]
    assert texts[0] == "## Sample\n\nWe looked at the lamp.\n\nIt was on.\n"
    assert "We switched it off." in texts[1] and len(texts) == 2
