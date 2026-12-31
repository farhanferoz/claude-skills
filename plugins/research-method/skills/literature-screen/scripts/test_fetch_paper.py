"""Tests for the paper tool, the browser tool and the rule that an unread paper has a finished search behind it (31 December 2026: papers were called
unreadable after one refused download, while open copies existed and one stood open in the owner's browser).

Run: python3 -m pytest scripts/test_fetch_paper.py -q   (from the skill folder; no network)
"""

import http.server
import json
import struct
import sys
import threading
import urllib.error
import urllib.parse
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_quotes
import fetch_paper
import from_browser

PDF = b"%PDF-1.4 the paper %%EOF\n"
PAPER = "https://journal.org/doc/12345.pdf"


def entry(folder: Path, name: str, address: str, body: bytes, headers: bytes = b"HTTP/1.1 200\0content-type:application/pdf\0set-cookie:secret\0", checksum: bool = True) -> None:
    """One file of Chromium's simple cache."""
    key = f"1/0/_dk_https://a.org https://a.org {address}".encode()
    end = lambda size, flags: struct.pack("<QIII4x", 0xF4FA6F45970D41D8, flags, 0, size)  # noqa: E731
    folder.mkdir(parents=True, exist_ok=True)
    head = struct.pack("<QIII4x", 0xFCFB6D1BA7725C30, 5, len(key), 0)
    (folder / f"{name}_0").write_bytes(head + key + body + end(len(body), 1) + headers + (b"k" * 32 if checksum else b"") + end(len(headers), 3 if checksum else 1))


def test_browser_copies_only_what_was_asked_for_and_only_from_browsers(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    brave = tmp_path / ".cache/BraveSoftware/Brave-Browser/Default/Cache/Cache_Data"
    entry(brave, "a", PAPER + "?token=signed", PDF)
    entry(brave, "b", "https://bank.org/statement-999999.pdf", PDF)
    entry(brave, "e", "https://bank.org/journal/9912345.pdf?session=12345", PDF)  # the words asked for are part of a longer one, or behind the "?"
    entry(brave, "f", "https://journal.org/view?id=77", PDF)
    entry(brave, "g", "https://journal.org/view?id=78", PDF + b"other %%EOF")
    (brave / "h_0").write_bytes((brave / "a_0").read_bytes()[:-30])  # still being written
    entry(brave, "c", "https://journal.org/page/777777", b"<html>", b"HTTP/1.1 200\0content-type:text/html\0", checksum=False)
    entry(tmp_path / ".var/app/com.chat/cache/Chat/QtWebEngine/1/Cache/Cache_Data", "d", "https://chat.org/12345.pdf", PDF)
    out = tmp_path / "out"
    assert from_browser.main(["journal 12345", "--host", "local", "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert [path.read_bytes() for path in out.iterdir()] == [PDF] and "token" not in printed and "bank" not in printed
    _, entries = from_browser.look(["journal 12345"], "local", every=True)
    assert [found["body"] for found in entries] == [PDF]  # not the half of it
    counts, entries = from_browser.look(["https://journal.org/view?id=77"], "local")
    assert [found["body"] for found in entries] == [PDF]
    counts, entries = from_browser.look(["https://chat.org/12345.pdf"], "local")
    assert counts["matches"] == 0 and not entries  # another program's cache is never opened
    assert from_browser.main(["journal 777777", "--host", "local", "--out", str(out)]) == 1
    assert "A PAGE, NO FILE" in capsys.readouterr().out
    for number in range(25):
        entry(brave, f"many{number}", f"https://archive.org/pdf/{number}", PDF)
    assert from_browser.main(["archive pdf", "--host", "local", "--out", str(out)]) == 2  # too many to be one file: none is sent
    assert from_browser.main([".org", "--host", "local", "--out", str(out)]) == 2


TITLE = "Tobit models for lopsided noise in small samples"
GOOD, OTHER, BROKEN, SECRET = "/files/good.pdf", "/files/other.pdf", "/files/broken.pdf", "/files/roses.pdf"


def pdf(*lines: str) -> bytes:
    """A real PDF of one page with these lines and enough words to be no scan."""
    text = b"".join(f"({line}) Tj 0 -14 Td ".encode() for line in [*lines, *["filler words of the text go here"] * 12])
    stream = b"BT /F1 10 Tf 40 780 Td " + text + b"ET"
    objects = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 800]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
        b"<</Length %d>>stream\n" % len(stream) + stream + b"\nendstream",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]
    body = b"%PDF-1.4\n" + b"".join(b"%d 0 obj" % number + thing + b"endobj\n" for number, thing in enumerate(objects, 1))
    return body + b"trailer<</Root 1 0 R>>\n%%EOF\n"


@pytest.fixture
def site(monkeypatch):
    """A server on this machine with pages and files; the address of its start, and the pages, which a test may add to. No database and no browser answers."""
    pages: dict[str, tuple[int, bytes]] = {
        GOOD: (200, pdf(TITLE, "Ann Li")),
        OTHER: (200, pdf("Lopsided noise in Tobit models with large samples", "Ann Li")),
        BROKEN: (200, b"%PDF-1.4 broken"),
        SECRET: (200, pdf("The reliability of roses", "as Li said once of Tobit")),
    }

    class Pages(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - the name the server calls
            status, content = pages.get(self.path.split("?")[0], (404, b"none"))
            self.send_response(status)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, *args: object) -> None:
            """Quiet."""

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pages)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    start = f"http://127.0.0.1:{server.server_port}"
    asked = fetch_paper.ask

    def here(url: str) -> tuple[bytes, str]:
        if url.startswith(start):
            return asked(url)
        if "api." in url or "arxiv" in url or "ebi.ac.uk" in url:  # the databases hold nothing
            return (b"<feed/>" if "arxiv" in url else b'{"results": [], "data": [], "resultList": {"result": []}}'), url
        raise ValueError("not on the open web")

    monkeypatch.setattr(fetch_paper, "ask", here)
    monkeypatch.setattr(fetch_paper, "WAITS_S", ())
    monkeypatch.setattr(fetch_paper, "is_public", lambda url: url.startswith("http"))
    monkeypatch.setattr(from_browser, "look", lambda asks, host: ({}, []))
    yield start, pages
    server.shutdown()


def run(out: Path, *urls: str) -> tuple[int, dict]:
    """The tool's own run, and its record."""
    code = fetch_paper.main([TITLE, "--author", "Li", "--out", str(out), *(part for url in urls for part in ("--url", url))])
    return code, json.loads((out / "fetch.json").read_text())


def test_the_paper_is_known_by_its_title_and_no_bad_answer_stops_the_search(site, tmp_path):
    start, pages = site
    pages["/item"] = (200, b'<a href="http://[bad]/x.pdf"></a><a href="file:///etc/secret.pdf"></a><meta content="/files/good.pdf" name="citation_pdf_url"><a href="/a b.pdf">')
    code, record = run(tmp_path / "a", start + SECRET, start + BROKEN, start + "/item")
    assert code == 0
    assert (record["text"], record["match"]) == (start + GOOD, "title and author")
    assert record["tried"][start + SECRET] == "another paper"
    assert TITLE in (tmp_path / "a" / "a_raw.txt").read_text()
    code, record = run(tmp_path / "b", start + OTHER)
    assert (code, record["match"]) == (0, str(fetch_paper.Match.LOOSE))
    code, record = run(tmp_path / "b2", start + OTHER, start + GOOD)  # the loose match does not win over the exact one behind it
    assert (code, record["text"]) == (0, start + GOOD)
    assert fetch_paper.match_of(f"we train {TITLE} here", TITLE, "Bishop") is fetch_paper.Match.LOOSE
    assert fetch_paper.match_of("Surveys of methods II, by Li", "Surveys of methods I", "Li") is not fetch_paper.Match.TITLE
    kept = tmp_path / "c" / "c.txt"  # what lies there already is never replaced or taken away
    kept.parent.mkdir()
    kept.write_text("the text")
    assert run(kept.parent, start + SECRET)[0] == 0
    assert kept.read_text() == "the text"


def test_databases_that_refuse_or_half_answer_and_what_stays_on_this_machine(site, tmp_path, monkeypatch):
    start, _ = site
    here, asked = fetch_paper.ask, []

    def database(url: str) -> tuple[bytes, str]:
        asked.append(url)
        if "semanticscholar" in url:
            raise urllib.error.HTTPError(url, 403, "no", None, None)
        if "openalex" in url and "filter=" in url:
            raise fetch_paper.Later("HTTP 429")
        if "openalex" in url:
            people = [{"author": {"display_name": "Ann Li"}}, {"author": None}]
            work = {"title": f"{TITLE}: more simulations and two real examples", "locations": [{"pdf_url": start + GOOD}], "authorships": people}
            return json.dumps({"results": [work, {"title": None, "locations": None, "authorships": None}]}).encode(), url
        return here(url)

    monkeypatch.setattr(fetch_paper, "ask", database)
    monkeypatch.setattr(fetch_paper, "read_scan", lambda pdf: (_ for _ in ()).throw(fetch_paper.Later("a scan")))
    scan = tmp_path / "own scan.pdf"
    scan.write_bytes(PDF)
    code, record = run(tmp_path / "a", str(scan))
    assert (code, record["text"]) == (0, start + GOOD)  # a like title by the author, asked after all else
    assert [route for route, end in record["routes"].items() if end.startswith("cut short")] == ["given", "openalex", "semantic scholar"]
    assert not any("scan" in urllib.parse.unquote(url) for url in asked)  # the path of a file of this machine goes nowhere
    assert fetch_paper.main(["Schrödinger bridges", "--author", "Li", "--out", str(tmp_path / "b")]) == 2
    assert any("arxiv" in url and "ö" in urllib.parse.unquote(url) for url in asked)


def test_only_the_open_web_is_asked_for_what_a_page_names():
    closed = ("http://127.0.0.1/x.pdf", "http://192.168.1.4/x.pdf", "file:///etc/x.pdf", "http://[bad]/x")
    assert [fetch_paper.is_public(url) for url in (*closed, "https://1.1.1.1/x")] == [False, False, False, False, True]


def test_a_silent_server_leaves_the_search_open_until_three_runs_apart(site, tmp_path, monkeypatch, capsys):
    start, pages = site
    pages["/busy.pdf"] = (429, b"later")
    out = tmp_path / "papers" / "a"
    for _ in range(4):  # at once after each other they count as one
        assert run(out, start + "/busy.pdf")[0] == 2
    monkeypatch.setattr(fetch_paper, "RUN_GAP_S", 0)
    assert [run(out, start + "/busy.pdf")[0] for _ in range(2)] == [2, 1]
    assert fetch_paper.main(["--waiting", str(out.parent)]) == 1
    listed = capsys.readouterr().out
    assert "TO OPEN: Li" in listed and "/busy.pdf" in listed.split("TO OPEN")[1]


def test_the_browser_is_the_last_route_and_a_sleeping_laptop_leaves_it_open(site, tmp_path, monkeypatch):
    start, _ = site

    def asleep(asks: list[str], host: str) -> None:
        raise ConnectionError("timed out")

    monkeypatch.setattr(from_browser, "look", asleep)
    code, record = run(tmp_path / "a", start + "/closed/12345")
    assert (code, record["routes"]["browser"][:9]) == (2, "cut short")
    statement = {"address": "https://bank.org/statement.pdf", "body": pdf("Account statement of Ann Li")}
    paper = {"address": "https://journal.org/open.pdf", "body": pdf(TITLE, "Ann Li")}
    monkeypatch.setattr(from_browser, "look", lambda asks, host: ({}, [statement, paper] if asks == [start + "/closed/12345"] else []))
    code, record = run(tmp_path / "a", start + "/closed/12345")
    assert (code, record["text"]) == (0, paper["address"])
    assert "bank.org" not in json.dumps(record)


def test_an_unread_paper_needs_a_finished_search(tmp_path, capsys):
    papers, note = tmp_path / "papers", tmp_path / "note.md"
    (papers / "gamma").mkdir(parents=True)
    note.write_text("## 1. Gamma 2019; folder `gamma` NOT READ IN FULL\nNot read because: no open copy.\n")
    check = lambda: (check_quotes.main([str(note), "--papers", str(papers)]), capsys.readouterr().out)  # noqa: E731
    code, out = check()
    assert code == 1 and "holds no whole fetch.json" in out
    routes = dict.fromkeys(fetch_paper.Route, "done")
    whole = {"author": "Gamma", "text": "", "routes": routes}
    record = papers / "gamma" / "fetch.json"
    record.write_text(json.dumps(whole | {"author": "Delta"}))
    code, out = check()
    assert code == 1 and "whom the heading does not name" in out
    record.write_text(json.dumps(whole))
    note.write_text(note.read_text().replace("Gamma 2019", "Delta 2021"))  # the folder's name is not the paper's author
    assert check()[0] == 1
    note.write_text(note.read_text().replace("Delta 2021", "Gamma 2019"))
    record.write_text(json.dumps(whole | {"routes": {**routes, "browser": "cut short: asleep"}}))
    code, out = check()
    assert code == 1 and "not finished (browser)" in out
    record.write_text(json.dumps(whole))
    code, out = check()
    assert code == 0 and "Papers read: 0 of 1 wanted" in out
    (papers / "gamma" / "gamma.txt").write_text("the text")
    code, out = check()
    assert code == 1 and "its text is there" in out
