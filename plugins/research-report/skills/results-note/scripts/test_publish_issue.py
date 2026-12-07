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


def test_two_equations_in_one_display_refused_and_a_chain_allowed() -> None:
    with pytest.raises(pi.NoteRefusedError, match="line 3: two equations|two equations"):
        pi.refuse_joined_equations("# T\n\n$$\n\\hat y = \\sum_k p_k m_k \\qquad \\hat s^2 = \\sum_k p_k v_k\n$$\n")
    with pytest.raises(pi.NoteRefusedError, match="two equations"):
        pi.refuse_joined_equations("$$R_K \\ge R_\\infty \\quad J_f = E[(f'/f)^2]$$\n")
    pi.refuse_joined_equations("$$\nh_1 \\le h_2 \\le h_3 = c \\quad\n$$\n\n$$\nP(y \\le q_k) = F(\\alpha_k - \\eta)\n$$\n")  # one relation chain each
    pi.refuse_joined_equations("Code `$$a = 1 \\quad b = 2$$` is not maths.\n")


def test_banned_terms_refused_in_prose_with_their_replacement(tmp_path: Path) -> None:
    terms_file = tmp_path / "terms.txt"
    terms_file.write_text("# project names\ntwo[- ]stage => regression by classification (RBC)\nplain network => feed-forward network (FFN)\n")
    terms = pi.load_banned_terms(terms_file)
    with pytest.raises(pi.NoteRefusedError, match=r"line 3: 'Two-stage' -> write 'regression by classification \(RBC\)'"):
        pi.refuse_banned_terms("# T\n\nTwo-stage beats the plain network.\n", terms)
    pi.refuse_banned_terms("Config `two_stage_base.yaml`, link [x](https://h.org/two-stage) and $a_{two stage}$.\n", terms)
    (tmp_path / "bad.txt").write_text("two-stage\n")
    with pytest.raises(ValueError, match="REGEX => replacement"):
        pi.load_banned_terms(tmp_path / "bad.txt")


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        ("## References\n\n- Gu S, Kelly B, Xiu D (2020). Empirical asset pricing via machine learning.\n", "line 3: a reference with no link"),
        ("**References.**\n- Cont R (2001). Empirical properties of asset returns.\n", "line 2: a reference with no link"),
        ("Data on [the site](https://www.nber.org/).\n", "front page"),
        ("See [his page](https://dachxiu.chicagobooth.edu/people/dacheng-xiu) for data.\n", "person's page"),
        ("| Gu, Kelly and Xiu | Dacheng Xiu's homepage |\n", "'homepage'"),
    ],
)
def test_references_must_reach_the_source(text: str, fragment: str) -> None:
    with pytest.raises(pi.NoteRefusedError, match=fragment):
        pi.refuse_indirect_references(text)


def test_direct_references_allowed() -> None:
    pi.refuse_indirect_references(
        "## References\n\n- Gu S et al. (2020). [Empirical asset pricing](https://doi.org/10.1093/rfs/hhaa009).\n"
        "- [Paper PDF](https://www.math.nyu.edu/~avellane/AvellanedaLeeStatArb20090616.pdf)\n\n## Next\n\n- an item with no link\n"
    )


def test_reading_copy_refused_when_a_display_breaks(tmp_path: Path) -> None:
    good = "# T\n\nText with `$$` in code.\n\n$$\na = 1\n$$\n\nand $b$.\n"
    assert pi.write_reading_copy(good, tmp_path, tmp_path / "good.html") == 1
    assert '<math display="block"' in (tmp_path / "good.html").read_text()
    broken = "# T\n\n$$\na = 1\n\nb = 2\n$$\n"  # a blank line inside a display ends it
    with pytest.raises(pi.NoteRefusedError, match="0 of 1 display formulas"):
        pi.write_reading_copy(broken, tmp_path, tmp_path / "broken.html")
    assert not (tmp_path / "broken.html").exists()
    with pytest.raises(pi.NoteRefusedError, match="1 of 2 display formulas"):
        pi.write_reading_copy("# T\n\n$$\na = 1\n$$\n\n$$\n\\badmacro{x}\n$$\n", tmp_path, tmp_path / "macro.html")
