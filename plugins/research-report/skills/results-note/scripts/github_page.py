"""A note as GitHub's page shows it: one HTML file and its PDF, made from GitHub's own HTML.

GitHub's Markdown API returns each formula as its source, marked as maths; the page then draws it in the browser with MathJax,
as MathML. So a render that the API calls fine can hold a formula that the page refuses, and a copy made by another program
(pandoc, LaTeX) looks different from the page (both on 2026-12-20: a note checked that way was posted with red error boxes).
This module does what the page does, in a headless browser, so that a reader reads the posted page before it is posted.

Needs a Chromium: `--browser`, `chromium` or `google-chrome` on the PATH, or Playwright's own. MathJax is fetched once and kept.
"""

from __future__ import annotations

import base64
import html
import re
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path

# Fact: the MathJax version in the script that draws GitHub's formulas, read on 2026-12-20.
MATHJAX_VERSION = "4.1.3"
MATHJAX_URL = "https://cdn.jsdelivr.net/npm/mathjax@{version}/tex-mml-chtml.js"
CACHE = Path.home() / ".cache" / "results-note"
PLAYWRIGHT_BROWSERS = ".cache/ms-playwright/chromium_headless_shell-*/*/*headless*shell"
BROWSER_NAMES = ("chromium", "chromium-browser", "google-chrome", "chrome")
BROWSER_SECONDS = 90
DRAW_MILLISECONDS = 20_000  # virtual time the browser gives the page's script before it writes the page out
# GitHub's issue page in the few rules that decide how a note looks: its column, text size, tables and pictures.
STYLE = """
body { max-width: 860px; margin: 24px auto; padding: 0 16px; font: 14px/1.5 -apple-system, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif; color: #1f2328; }
h1, h2 { border-bottom: 1px solid #d1d9e0; padding-bottom: .3em; } h1 { font-size: 2em; } h2 { font-size: 1.5em; margin-top: 24px; }
table { border-collapse: collapse; display: block; max-width: 100%; overflow: auto; } th, td { border: 1px solid #d1d9e0; padding: 6px 13px; }
tr:nth-child(2n) { background: #f6f8fa; } img { max-width: 100%; } math { font-size: 1.1em; } .flash-error { background: #ffebe9; border: 1px solid #ff8182; padding: 8px; }
@page { size: A4; margin: 14mm; } @media print { h2 { break-after: avoid; } tr, img { break-inside: avoid; } img { max-height: 225mm; }  /* a tall picture stays whole, under its heading */
  table { display: table; width: 100%; } table.whole { break-inside: avoid; } tr:nth-child(2n) { background: none; }  /* the PDF is read as a paper is: thin rules between rows, no boxes */
  th { text-align: left; } td:first-child { min-width: 7em; } th, td { border: 0; border-bottom: 1px solid #d1d9e0; padding: 5px 8px; } thead th { border-bottom: 1.5px solid #59636e; vertical-align: bottom; } .number { text-align: right; } }
"""
WHOLE_ROWS = 10  # a table of at most so many rows is never cut by the end of a printed page; a longer one kept whole leaves most of a page empty (24 Dec 2026)
SETUP = "window.MathJax = {startup: {typeset: false}, options: {enableMenu: false}};"  # only tex2mml is used, as on GitHub's page
DRAW = """
const plain = document.createElement('textarea');  // the API escapes a formula's < > & twice, and GitHub's page decodes them once more
MathJax.startup.promise.then(() => {
  document.querySelectorAll('math-renderer').forEach((el) => {
    plain.innerHTML = el.textContent;
    const tex = plain.value.trim().replace(/^\\$+|\\$+$/g, '');
    try { el.innerHTML = MathJax.tex2mml(tex, {display: el.classList.contains('js-display-math')}); }
    catch (error) { el.innerHTML = '<merror>' + String(error) + '</merror>'; }
  });
  const number = /^[\\s~\u2248<>+\u2212-]*\\d[\\d,.]*(\\s*(%|\u00b1|\u00d7|points?|ms|s|min|h)?\\s*[\\d.,]*\\s*%?)$/;  // a cell that is a number, with its sign, unit or error
  document.querySelectorAll('table').forEach((table) => {
    const rows = [...table.querySelectorAll('tbody tr')];
    if (rows.length <= WHOLE_ROWS) table.classList.add('whole');
    [...table.querySelectorAll('thead th')].forEach((head, column) => {
      const cells = rows.map((row) => row.children[column]).filter((cell) => cell && cell.textContent.trim());
      if (cells.length && cells.every((cell) => number.test(cell.textContent.trim()))) [head, ...cells].forEach((cell) => cell.classList.add('number'));
    });
  });
  document.querySelectorAll('script, style[id^=MJX]').forEach((s) => s.remove());
});
"""
# The element MathJax writes for a drawn formula; GitHub's own wrapper, `<math-renderer`, is not one (a format fact).
_DRAWN = re.compile(r"<math[\s>]")
# Facts of MathJax's output: an error is an <merror>, and a command it does not know is written out in red.
_NOT_DRAWN = re.compile(r"<merror|mathcolor=\"red\"")
_FORMULA = re.compile(r"<math-renderer\b.*?</math-renderer>", re.DOTALL)


class PageError(RuntimeError):
    """The page could not be made, or a formula on it is not drawn; the message names what to do."""


def browser(named: str | None = None) -> str:
    """The browser to draw with: the one named, one on the PATH, or Playwright's newest."""
    if named:
        return named
    ours = sorted((p for p in Path.home().glob(PLAYWRIGHT_BROWSERS) if p.is_file() and "." not in p.name), key=lambda p: p.stat().st_mtime)
    found = str(ours[-1]) if ours else next(filter(None, map(shutil.which, BROWSER_NAMES)), None)
    if found is None:
        raise PageError("no Chromium found to draw the page: run `playwright install chromium`, or name one with --browser")
    return found


def mathjax() -> Path:
    """The MathJax script, fetched once."""
    path = CACHE / f"mathjax-{MATHJAX_VERSION}.js"
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(MATHJAX_URL.format(version=MATHJAX_VERSION), timeout=60) as answer:  # noqa: S310 - a fixed https address
            path.write_bytes(answer.read())
    return path


def run_browser(command: list[str]) -> str:
    """What the browser prints when run on a page of our own with `command` (its program first); explainer-page takes its pictures with it too."""
    with tempfile.TemporaryDirectory(prefix="note-page-") as profile:
        base = [command[0], "--headless", "--no-sandbox", "--disable-gpu", "--allow-file-access-from-files", f"--user-data-dir={profile}"]
        done = subprocess.run([*base, *command[1:]], capture_output=True, text=True, timeout=BROWSER_SECONDS, check=False)
    if done.returncode:
        raise PageError(f"the browser failed ({done.returncode}): {done.stderr.strip()[-400:]}")
    return done.stdout


def _pictures(rendered: str, pictures: dict[str, Path]) -> str:
    """GitHub's HTML with each picture of `pictures` (address -> local file) put into the page itself."""

    def embed(match: re.Match[str]) -> str:
        tag = html.unescape(match.group(0))
        path = next((p for address, p in pictures.items() if address in tag), None)
        if path is None:
            return match.group(0)
        kind = path.suffix.lower().lstrip(".").replace("jpg", "jpeg")
        return f'<img alt="{html.escape(path.name)}" src="data:image/{kind};base64,{base64.b64encode(path.read_bytes()).decode()}">'

    return re.sub(r"<img\b[^>]*>", embed, rendered)


def draw(rendered: str, title: str, pictures: dict[str, Path], out: Path, browser_path: str | None = None) -> tuple[Path, Path]:
    """Write `page.html` and `page.pdf` into `out`: `rendered` (GitHub's HTML of the note) as GitHub's page shows it.

    Raises `PageError` naming each formula that MathJax could not draw.
    """
    program = browser(browser_path)
    page, pdf = out / "page.html", out / "page.pdf"
    body = f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>{STYLE}</style></head><body>{_pictures(rendered, pictures)}'
    with tempfile.NamedTemporaryFile("w", suffix=".html", dir=out, delete=False) as draft:
        draft.write(f'{body}<script>{SETUP}</script><script src="{mathjax().as_uri()}"></script><script>const WHOLE_ROWS = {WHOLE_ROWS};{DRAW}</script></body></html>')
    source = Path(draft.name)
    try:
        page.write_text(run_browser([program, f"--virtual-time-budget={DRAW_MILLISECONDS}", "--dump-dom", source.as_uri()]))
    finally:
        source.unlink()
    shown = page.read_text()
    bad = [m.group(0) for m in _FORMULA.finditer(shown) if _NOT_DRAWN.search(m.group(0)) or not _DRAWN.search(m.group(0))]
    if bad:
        sources = [html.unescape(re.sub(r"<[^>]+>", " ", b)).split() for b in bad]
        raise PageError(f"{len(bad)} formulas are not drawn on the page:\n  " + "\n  ".join(" ".join(s)[:120] for s in sources))
    run_browser([program, "--no-pdf-header-footer", f"--print-to-pdf={pdf}", page.as_uri()])
    return page, pdf
