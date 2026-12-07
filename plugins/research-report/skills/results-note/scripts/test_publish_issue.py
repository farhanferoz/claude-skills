"""Tests for publish_issue: what stops a note before it reaches an issue. No network.

Run: python3 -m pytest plugins/research-report/skills/results-note -q   (under a second)
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish_issue as pi

INLINE = '<math-renderer class="js-inline-math" style="display: inline-block">$x$</math-renderer>'
DISPLAY = '<math-renderer class="js-display-math" style="display: block">$$\na\n$$</math-renderer>'


def _no_upload(path: Path) -> str:
    raise AssertionError(f"unexpected upload of {path}")


def test_internal_sources_dropped_and_code_above_refused() -> None:
    note = "# T\n\nBody line.\n\n## Internal sources\n\n- job 1234567 in /home/me/run\n"
    body = pi.build_body(note, Path("."), pi.INTERNAL_CODE_RES, _no_upload)
    assert "1234567" not in body
    assert "/home/me" not in body
    with pytest.raises(pi.NoteRefusedError, match="job number"):
        pi.build_body("# T\n\nRan as job 1234567.\n\n## Internal sources\n", Path("."), pi.INTERNAL_CODE_RES, _no_upload)
    identifiers = "arXiv:physics/0605197, doi:10.1080/0015198X.2026.1, papers.cfm?abstract_id=6615698.\n"
    assert "0605197" in pi.build_body(identifiers, Path("."), pi.INTERNAL_CODE_RES, _no_upload)  # published identifiers are not job numbers


@pytest.mark.parametrize(
    ("note", "fragment"),
    [
        ("# T\n\n$$\na = b\\, c\n$$\n", r"line 4: '\\\\,'"),
        ("# T\n\nThe set $\\{x\\}$ here.\n", r"line 3: '\\\\\{'"),
        ("# T\n\nText\n$$w = -\\,\\eta$$\n", r"line 4: '\\\\,'"),
    ],
)
def test_markdown_escapes_in_maths_refused(note: str, fragment: str) -> None:
    with pytest.raises(pi.NoteRefusedError, match=fragment):
        pi.build_body(note, Path("."), pi.INTERNAL_CODE_RES, _no_upload)
    allowed = "Code `$a\\,b$` stays, $\\sum_k x_k$ is maths, and a price is \\$5.\n"
    assert "\\sum_k" in pi.build_body(allowed, Path("."), pi.INTERNAL_CODE_RES, _no_upload)


def test_project_pattern_adds_to_the_shared_list() -> None:
    patterns = pi.internal_patterns([r"\bTKT-\d+\b"])
    with pytest.raises(pi.NoteRefusedError, match="TKT-12"):
        pi.build_body("See TKT-12.\n", Path("."), patterns, _no_upload)
    with pytest.raises(pi.NoteRefusedError, match="job number"):
        pi.build_body("Job 1234567.\n", Path("."), patterns, _no_upload)


def test_local_images_rewritten_through_uploader(tmp_path: Path) -> None:
    (tmp_path / "figures").mkdir()
    (tmp_path / "figures" / "a.png").write_bytes(b"png")
    text = "![A](figures/a.png) and ![web](https://example.org/w.png) and `![code](figures/a.png)`\n"
    out = pi.rewrite_images(text, tmp_path, lambda p: f"https://up/{p.name}")
    assert out == "![A](https://up/a.png) and ![web](https://example.org/w.png) and `![code](figures/a.png)`\n"


@pytest.mark.parametrize(
    ("text", "fragment"),
    [("[the data](data.csv)\n", "not an image"), ("![gone](figures/missing.png)\n", "not found"), ("![v](figures/a.svg)\n", "convert it to PNG")],
)
def test_other_local_links_refused(tmp_path: Path, text: str, fragment: str) -> None:
    with pytest.raises(pi.NoteRefusedError, match=fragment):
        pi.rewrite_images(text, tmp_path, _no_upload)


@pytest.mark.parametrize(
    ("html", "fragment"),
    [
        ("<pre><code>x = 1</code></pre>", "code block"),
        (f'<p>{INLINE}</p><math-renderer class="js-inline-math">$a<em>b</em>c$</math-renderer>', "italics inside maths"),
        ('<p dir="auto">text<br>\n$$<br>\nx<br>\n$$</p>', "literal"),
    ],
)
def test_render_check_refuses(html: str, fragment: str) -> None:
    with pytest.raises(pi.NoteRefusedError, match=fragment):
        pi.check_render(html)


def test_render_check_counts_formulas_and_allows_em_and_code_outside_maths() -> None:
    html = f"<p><em>word</em> {INLINE} {INLINE} <code>$$</code></p><p>{DISPLAY}</p>"
    assert pi.check_render(html) == pi.RenderCounts(inline=2, display=1)


def test_dry_run_uploads_nothing_and_writes_body(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "a.png").write_bytes(b"png")
    note = tmp_path / "note.md"
    note.write_text("Wrapped\nline.\n\n![A](a.png)\n\n## Internal sources\n\n/home/x\n")
    monkeypatch.setattr(pi, "render_markdown", lambda body, repo: f"<p>{INLINE}</p>")
    monkeypatch.setattr(pi, "upload", lambda *a, **k: _no_upload(Path("x")))
    out = tmp_path / "out"
    code = pi.main([str(note), "--repo", "o/r", "--issue", "1", "--out", str(out), "--upload-cache", str(tmp_path / "c.json")])
    body = (out / "body.md").read_text()
    assert code == 0
    assert "Wrapped line." in body
    assert "https://example.invalid/uploaded/a.png" in body
    assert "/home/x" not in body
