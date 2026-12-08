"""Tests for candidates: searches and snowball rounds from both databases accumulate in one table, in relevance order, each paper once.

Run: python3 -m pytest scripts/test_candidates.py -q   (from the skill folder; no network, under a second)
"""

import io
import json
import sys
import urllib.error
import urllib.parse
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidates
from candidates import main

A = {"paperId": "a1", "title": "Mixtures | of experts", "year": 1991, "venue": "Neural Computation", "citationCount": 5000, "externalIds": {}, "openAccessPdf": None}
B = {"paperId": "b2", "title": "Gated width", "year": 2021, "venue": "", "citationCount": 3, "externalIds": {"ArXiv": "2103.13258"}, "openAccessPdf": {"url": ""}}
C = {"paperId": "c3", "title": "Snowballing", "year": 2014, "venue": "EASE", "citationCount": 900, "externalIds": {}, "openAccessPdf": {"url": "https://example.org/c.pdf"}}
D = {"paperId": "d4", "title": "A citing paper", "year": 2024, "venue": "", "citationCount": 0, "externalIds": {}, "openAccessPdf": None}
W_SAME_AS_A = {"id": "https://openalex.org/W9", "display_name": "Mixtures of Experts", "publication_year": 1991, "cited_by_count": 4800}
W_NEW = {
    "id": "https://openalex.org/W7",
    "display_name": "Hybrid Monte Carlo",
    "publication_year": 1987,
    "cited_by_count": 4000,
    "primary_location": {"source": {"display_name": "Physics Letters B"}},
}


def fake_fetch(url: str, headers: dict[str, str]) -> dict:
    path = url.split("?")[0]
    if path.endswith("/paper/search"):
        return {"data": [B, A], "next": None}  # relevance order: the less-cited paper first
    if path.endswith("/references"):
        return {"data": [{"citedPaper": A}, {"citedPaper": C}, {"citedPaper": {"paperId": None}}], "next": None}
    if path.endswith("/citations"):
        return {"data": [{"citingPaper": D}], "next": None}
    if "/works/" in path:
        return {"id": "https://openalex.org/W5"}
    if "cited_by%3AW5" in url:
        return {"results": [W_SAME_AS_A, W_NEW]}
    return {"data": [], "results": [], "next": None}


def test_rows_accumulate_once_each_in_relevance_order(tmp_path, capsys):
    table = tmp_path / "candidates.md"
    assert main(["search", "gated width", "--out", str(table)], fetch=fake_fetch) == 0
    assert main(["snowball", "arXiv:2103.13258", "--direction", "both", "--out", str(table)], fetch=fake_fetch) == 0
    assert main(["snowball", "W5", "--source", "openalex", "--direction", "backward", "--out", str(table)], fetch=fake_fetch) == 0
    lines = table.read_text().splitlines()
    rows = [line for line in lines[2:] if line.startswith("| ")]
    assert lines[0].startswith("| id |") and sum(line.startswith("| id |") for line in lines) == 1
    assert [r.split(" | ")[0] for r in rows] == ["| b2", "| a1", "| c3", "| d4", "| W7"]  # B before A despite fewer citations; A once across both databases
    assert "Mixtures \\| of experts" in rows[1] and "https://arxiv.org/pdf/2103.13258" in rows[0]
    assert "s2 references of arXiv:2103.13258" in rows[2] and "s2 citations of arXiv:2103.13258" in rows[3]
    assert "Physics Letters B" in rows[4] and "openalex references of W5" in rows[4]
    assert "1 new candidates, 1 already listed" in capsys.readouterr().out.splitlines()[-1]
    untitled = [{"id": f"https://openalex.org/W{i}0", "display_name": None} for i in range(2)]
    assert main(["search", "x", "--source", "openalex", "--out", str(table)], fetch=lambda url, headers: {"results": untitled}) == 0
    assert "2 new candidates" in capsys.readouterr().out  # papers without a title are told apart by their ids


LIMIT = 300  # one and a half OpenAlex pages: the last page is the one the old paging got wrong


def test_openalex_pages_reach_the_limit_without_gaps(tmp_path):
    asked = []

    def pages(url: str, headers: dict[str, str]) -> dict:
        query = urllib.parse.parse_qs(url.split("?")[1])
        asked.append(query)
        page, size = int(query["page"][0]), int(query["per-page"][0])
        return {"results": [{"id": f"W{(page - 1) * size + i}", "display_name": f"paper {(page - 1) * size + i}"} for i in range(size)]}

    table = tmp_path / "candidates.md"
    assert main(["search", "x", "--source", "openalex", "--limit", str(LIMIT), "--out", str(table)], fetch=pages) == 0
    ids = [line.split(" | ")[0].removeprefix("| ") for line in table.read_text().splitlines()[2:] if line.startswith("| ")]
    assert ids == [f"W{i}" for i in range(LIMIT)]  # results 1-300, none skipped, none repeated


def test_refusals_stop_with_the_remedy_and_never_print_the_key(monkeypatch):
    monkeypatch.setattr(candidates, "PACE_S", 0)
    answers = [urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO()), urllib.error.URLError("down"), io.BytesIO(json.dumps({"data": []}).encode())]

    def urlopen(request: object, timeout: float) -> io.BytesIO:
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(candidates.urllib.request, "urlopen", urlopen)
    assert candidates.http_fetch("https://api.example/x?api_key=SECRET", {}, backoff_s=0) == {"data": []}  # a busy pool and a network error are waited out
    answers[:] = [urllib.error.HTTPError("u", 404, "no", {}, io.BytesIO(b"not found"))]
    with pytest.raises(SystemExit) as stop:
        candidates.http_fetch("https://api.example/x?api_key=SECRET", {}, backoff_s=0)
    assert "SECRET" not in str(stop.value) and "check the paper id" in str(stop.value)
    answers[:] = [urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO())] * 3
    with pytest.raises(SystemExit) as stop:
        candidates.http_fetch("https://api.example/x?api_key=SECRET", {}, retries=2, backoff_s=0)
    assert "SECRET" not in str(stop.value) and "refused 3 times" in str(stop.value) and "personal key" in str(stop.value)
