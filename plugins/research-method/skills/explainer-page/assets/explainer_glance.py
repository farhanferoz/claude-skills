"""First glance, made by the build: a picture of each section as its reader first meets it, and no page to the owner before each has passed.

    explainer_glance.py PAGE --agreement FILE [--served DIR]                       a demo: its sections that still need a reader
    explainer_glance.py PAGE --message "<its one point>" --reader "<the owner's words>"      a sketch or another interactive page: its first screen

The owner, 21 Dec 2026, after a page's sketch had reached them unread: "for images, we have one glance check on it. We should have something similar for
demo as well", and "we should make it a part of ... the process that generates the demo". So a builder ends with `check_glance`. It draws the page in a
browser, takes for each section what stands from its question down to its first picture, and its takeaway (nothing moved or unfolded), and raises
GlanceError while a section has no passing read of exactly that picture. The pictures lie beside the page, in `<page>_glance/`. Until 23 Dec 2026 a picture
left out what stood between the first sentence and the figure: readers passed 13 sections whose equations were below their figures, and nobody could see it.

The reads are the figure check's (figure-workflow, `figure_read.py`): one fresh reader looks, says the point, answers its questions, and only then sees the
section's message. The brief describes the reader in the owner's words, from the agreement file. A section that did not change keeps its read. Where
`figure_read.py` is not installed the pictures are taken, and the reader's report that `explainer_publish` asks for carries the `glance` lines.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import tempfile
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import ModuleType

from explainer_agreement import Agreement, AgreementError, reader_words, section_messages
from explainer_budget import BudgetError
from explainer_defined import DefinedError, check_page
from sibling_plugin import sibling_plugin

# The browser that draws a page is run by results-note too; its code lives in the research-report plugin.
BROWSER_DIR = sibling_plugin("research-report", "skills/results-note/scripts")
sys.path.insert(0, str(BROWSER_DIR))
try:
    import github_page
except ImportError as missing:
    msg = f"github_page.py not found in {BROWSER_DIR}: install the research-report plugin from the same marketplace"
    raise SystemExit(msg) from missing

#: Where figure_read.py is installed, the first that holds it.
TOOL_DIRS = tuple(Path(d).expanduser() / "hooks" / "lib" for d in (os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude", "~/.claude"))
WIDTH, HEIGHT, SCALE = 1180, 900, 1.25  # a laptop's window, and its pixels to a CSS pixel; the command's flags change the first two
BROWSERS_AT_ONCE = min(8, os.cpu_count() or 1)
DRAW_MILLISECONDS = 6_000  # virtual time a page's own scripts get before the picture is taken
SETTLE_MILLISECONDS = 1_000  # of which this much before the sections are opened, and as much again before the rest is hidden

#: Without these the same page gives another picture now and then, a strip one pixel wide, and an untouched section loses its read (22 Dec 2026).
SAME_PICTURE = ("--disable-partial-raster", "--disable-threaded-animation", "--run-all-compositor-stages-before-draw", "--num-raster-threads=1")

#: Shows one section's first glance and hides the rest; with no section in the address, writes each one's height in place of the page.
_SHOW = """
<script>window.addEventListener('load', () => setTimeout(() => {
  const ids = %(ids)s, wanted = decodeURIComponent(location.hash.replace('#glance=', '')), hidden = [];
  const takeaway = '[data-slot="takeaway"]', drawings = 'svg,canvas,img,.js-plotly-plot';
  document.querySelectorAll('.fold').forEach(s => s.classList.add('open'));
  window.dispatchEvent(new Event('resize'));
  const has = (e, what) => e.matches(what) || e.querySelector(what) !== null;
  const icon = x => x.matches('svg') && x.closest('p, li, h3, h4, h5, div, dd, dt, figcaption, blockquote, pre')?.matches('p, li, h3, h4, h5') && ![...x.querySelectorAll('text')].some(t => t.textContent.trim());
  const holds = what => e => [e, ...e.querySelectorAll(what)].some(x => x.matches(what) && !x.closest('.katex, mjx-container, details') && !icon(x));
  const hide = e => { hidden.push([e, e.style.cssText]); e.style.setProperty('display', 'none', 'important'); };
  const show = id => {
    const head = document.getElementById(id), inside = head.closest('.fold')?.querySelector('.inside'), parts = inside ? [...inside.children] : [];
    if (!inside) for (let e = head.nextElementSibling; e && !has(e, 'h2'); e = e.nextElementSibling) parts.push(e);
    const first = [drawings, 'table'].map(what => parts.findIndex(holds(what))).find(k => k >= 0) ?? parts.length;  // a table only where nothing is drawn
    const kept = parts.filter((e, k) => k <= first || has(e, takeaway)), top = inside ? head.closest('.fold') : head.parentElement;
    parts.filter(e => !kept.includes(e)).forEach(hide);
    if (!inside) [...top.children].filter(e => e !== head && !kept.includes(e)).forEach(hide);
    for (let e = top; e !== document.body; e = e.parentElement) [...e.parentElement.children].filter(x => x !== e).forEach(hide);
    if (head.firstChild?.nodeType === 3) head.firstChild.data = head.firstChild.data.replace(/^\\s*\\w{1,3}\\.\\s+/, '');
    return Math.ceil(Math.max(...[head, ...kept].map(e => e.getBoundingClientRect().bottom)) + scrollY + 16);
  };
  setTimeout(() => {
    if (ids.includes(wanted)) { show(wanted); scrollTo(0, 0); return; }
    const heights = {};
    for (const id of ids) { heights[id] = show(id); while (hidden.length) { const [e, css] = hidden.pop(); e.style.cssText = css; } }
    document.documentElement.innerHTML = '<pre id="heights">' + JSON.stringify(heights) + '</pre>';
  }, %(settle)d);
}, %(settle)d));</script>
"""


class GlanceError(ValueError):
    """The page may not go to the owner yet: a section has no passing first-glance read of this version."""


def reading_tool() -> ModuleType | None:
    """The figure check's `figure_read`, None where it is not installed."""
    home = next((d for d in TOOL_DIRS if (d / "figure_read.py").is_file()), None)
    if home is None:
        return None
    sys.path.insert(0, str(home))
    import figure_read  # noqa: PLC0415 - its folder is known only now

    return figure_read


def crops_folder(page: Path) -> Path:
    """Where a page's first-glance pictures lie."""
    return page.parent / f"{page.stem}_glance"


def take(page: Path, pictures: Mapping[str, Path], width: int = WIDTH, height: int = HEIGHT) -> None:
    """Writes the first-glance picture of each section of ``page`` (``<h2 id>`` -> file); the id "" is the page's first screen, ``height`` tall."""
    if not pictures:
        return
    program = github_page.browser()
    flags = [*SAME_PICTURE, "--hide-scrollbars", f"--virtual-time-budget={DRAW_MILLISECONDS}", f"--force-device-scale-factor={SCALE}"]
    ids = [i for i in pictures if i]
    with tempfile.TemporaryDirectory(prefix="glance-") as work:
        copy = Path(work) / "page.html"
        base = f'<base href="{html.escape(page.resolve().as_uri())}">'
        text = page.read_text()
        head = re.search(r"<head\b[^>]*>", text, re.IGNORECASE)
        at = head.end() if head else 0
        copy.write_text(text[:at] + base + text[at:] + _SHOW % {"ids": json.dumps(ids), "settle": SETTLE_MILLISECONDS})
        tall = {"": height}
        if ids:
            answer = re.search(r'<pre id="heights">(.*?)</pre>', github_page.run_browser([program, *flags, f"--window-size={width},{height}", "--dump-dom", copy.as_uri()]))
            if answer is None:
                raise GlanceError(f"{page}: the browser could not lay out sections {', '.join(ids)}: open the page and look at its console")
            tall |= json.loads(html.unescape(answer.group(1)))

        def shoot(section: str) -> None:
            out = pictures[section]
            out.parent.mkdir(parents=True, exist_ok=True)
            out.unlink(missing_ok=True)
            address = f"{copy.as_uri()}#glance={section}" if section else page.resolve().as_uri()
            github_page.run_browser([program, *flags, f"--window-size={width},{tall[section]}", f"--screenshot={out.resolve()}", address])
            if not out.is_file():  # the browser says nothing when a window is too tall for it
                raise GlanceError(f"{page}: no picture of section '{section}', {tall[section]} pixels tall: shorten what it shows at first glance")

        with ThreadPoolExecutor(BROWSERS_AT_ONCE) as pool:
            list(pool.map(shoot, pictures))


def check_glance(page: Path, sections: Sequence[str | None], to_read: Mapping[str, str], agreement: Path, width: int = WIDTH) -> None:
    """The build's last step: takes the pictures and refuses while a section of ``to_read`` has no passing read of its own.

    ``sections`` are the page's ``<h2 id>`` in order, ``to_read`` those that need a reader (id -> the section's name in the agreement file).
    The pictures just before a section to read are taken too: its reader sees them first, as a reader of the page does.
    """
    if not sections or None in sections:
        raise GlanceError(f"{page}: {'it has no section' if not sections else 'a section has no id'}: give every <h2> the id its agreement row names, or read a page without sections with --message")
    messages, reader = section_messages(agreement, list(to_read.values())), reader_words(agreement)
    accepted = Agreement.load(agreement).accepted
    if waiting := [i for i, name in to_read.items() if name.lower() not in accepted]:
        check_page(page.read_text(), waiting, agreement)
    tool = reading_tool()
    conf = tool.settings() if tool else {}
    context = conf.get("earlier_figures", 0)
    wanted = {j for k, i in enumerate(sections) if i in to_read for j in range(max(0, k - context), k + 1)}
    pictures = {sections[k]: crops_folder(page) / f"{to_read.get(sections[k], sections[k])}.png" for k in sorted(wanted)}
    held = tool.page_crops(page.resolve(), conf) if tool else None
    here = crops_folder(page.resolve())  # the same page built elsewhere has pictures of its own, and those lying here may be of an older version
    if held is None or not all(p.is_file() for p in pictures.values()) or any(c.parent != here or not c.is_file() or tool.digest(c) != sha for c, sha in held):
        take(page, pictures, width)  # else this very page has had its pictures taken
    for old in set(crops_folder(page).glob("*.png")) - set(pictures.values()):
        old.unlink()
    judge(page, {pictures[i].resolve(): messages[name] for i, name in to_read.items()}, [p.resolve() for p in pictures.values()], reader)


def judge(page: Path, messages: Mapping[Path, str], order: Sequence[Path], reader: str) -> None:
    """Ties the pictures to this version of the page and raises GlanceError while one has not passed; prints what is left open once a picture's reads are used."""
    tool = reading_tool()
    if tool is None:
        print(f"first-glance pictures: {crops_folder(page)} (figure_read.py is not installed: the reader's report carries the `glance` lines)")
        return
    conf = tool.settings()
    tool.register_page(page.resolve(), messages, order, reader, conf)
    if problem := tool.page_refusal(page.resolve(), conf["open_marker"], conf):
        raise GlanceError(f"the page is drawn, and it may not go to the owner yet. {problem[1]}")
    left = tool.page_problems(page.resolve(), "", conf)
    for _, _, remedy in left:
        print(f"first glance: {remedy}")
    print(f"first glance: {len(messages) - len(left)} of {len(messages)} sections passed" + (f", {len(left)} go to the owner only with their open questions" if left else ""))


def main() -> int:
    """Takes a page's first-glance pictures and says what is left to read."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("page", type=Path)
    parser.add_argument("--agreement", type=Path)
    parser.add_argument("--served", type=Path, help="the folder the owner views: a section unchanged there needs no reader")
    parser.add_argument("--message", default="")
    parser.add_argument("--reader", default="")
    parser.add_argument("--width", type=int, default=WIDTH)
    parser.add_argument("--height", type=int, default=HEIGHT)
    args = parser.parse_args()
    import explainer_publish  # noqa: PLC0415 - it imports this module

    text = args.page.read_text()
    sections = explainer_publish.section_ids(text)
    try:
        if args.agreement:
            left = explainer_publish.sections_to_read(text, args.served, args.agreement)
            check_glance(args.page, sections, {i: i for i in left}, args.agreement, args.width)
        elif len(sections) > 1:
            raise GlanceError(f"{args.page} has {len(sections)} sections, and its first screen shows one: give --agreement FILE (`## Reader`, `## Messages`), so that each is read")
        elif args.message and args.reader:
            picture = (crops_folder(args.page) / "first_screen.png").resolve()
            take(args.page, {"": picture}, args.width, args.height)
            judge(args.page, {picture: args.message}, [picture], args.reader)
        else:
            parser.error("give --agreement FILE, or --message and --reader for a page without sections")
    except (GlanceError, AgreementError, BudgetError, DefinedError, github_page.PageError) as refusal:
        print(refusal, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
