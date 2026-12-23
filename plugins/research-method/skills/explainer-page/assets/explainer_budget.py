"""Density check for an explainer page: no slot of a section denser than a document the owner approved.

There are no typed word limits (the owner, 30 Nov 2026: "no stuff like word limit is x ... we can have much longer
plans. But still not text heavy"). A page may have more sections and more symbols; what it may not have is a lead,
caption, takeaway or block of extra text longer than the reference's longest paragraph, or a symbol entry longer
than the reference's longest table cell. The reference is measured by density.lua, the one implementation the
research-plan checker also uses, run through pandoc. Maths is not counted: a formula is not prose.

Use from a builder:

    from explainer_budget import Budget, Section, check_page, word_table
    budget = Budget.from_reference(path_to_approved_document)   # or None: density printed, not checked
    sections = [Section(title, lead, symbols, captions, takeaway, extra) for row in rows]
    print(word_table(sections, budget))
    check_page(sections, budget)       # raises BudgetError naming every slot denser than the reference

The written page itself (the rendered HTML, which the slot objects never see) is checked by `check_written` against a
`Standard` measured from the page the owner named as the standard: see the second half of this module.
"""

from __future__ import annotations

import html
import json
import re
import subprocess
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from html.parser import HTMLParser
from pathlib import Path

from sibling_plugin import sibling_plugin

#: Inline and display maths as the explainer builders write them: \( \), \[ \], $ $, $$ $$ (a format fact).
_MATHS = re.compile(r"\\\(.*?\\\)|\\\[.*?\\\]|\$\$.*?\$\$|\$[^$]*\$", re.S)
_TAG = re.compile(r"<[^>]+>")
#: Block-level tags that end one unit of extra text (a paragraph, table cell or list item: a format fact).
_BLOCK = re.compile(r"</?(?:p|td|th|li|tr|div|dt|dd|br)\b[^>]*>", re.I)
_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’.,%/-]*")
#: The shared measure, in the research-report plugin (a layout fact).
DENSITY_LUA = sibling_plugin("research-report", "skills/research-plan/assets/density.lua")


def _clean(text: str) -> str:
    """`text` as a reader sees it: maths and HTML tags removed, entities decoded."""
    return html.unescape(_TAG.sub(" ", _MATHS.sub(" ", text)))


def prose_words(text: str) -> int:
    """Words of prose in `text`: maths and HTML tags removed, entities decoded."""
    return len(_WORD.findall(_clean(text)))


@dataclass(frozen=True)
class Budget:
    """The densest units of the reference: its longest paragraph and its longest table cell, in words."""

    paragraph: int
    cell: int
    reference: str

    @classmethod
    def from_reference(cls, path: Path, density_lua: Path = DENSITY_LUA) -> Budget:
        """Measure an approved document (Markdown, or anything pandoc reads) with density.lua."""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "density.json"
            cmd = ["pandoc", str(path), "-L", str(density_lua), "-M", f"density-out={out}", "-t", "plain",
                   "-o", str(Path(tmp) / "unused.txt")]
            done = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if done.returncode != 0 or not out.exists():
                msg = f"cannot measure the reference {path} with {density_lua}: {done.stderr.strip()[-300:]}"
                raise BudgetError(msg)
            maxima = json.loads(out.read_text())
        return cls(paragraph=maxima["paragraph"], cell=maxima["cell"], reference=Path(path).name)


@dataclass(frozen=True)
class Section:
    """The prose slots of one section, as the builder renders them."""

    title: str
    lead: str
    symbols: Sequence[tuple[str, str]] = ()
    captions: Sequence[str] = ()
    takeaway: str = ""
    extra: str = ""

    def units(self) -> list[tuple[str, str, int]]:
        """Every unit as (slot, kind, words): kind "paragraph" or "cell", the reference measure it is held to."""
        out = [("lead", "paragraph", prose_words(self.lead)), ("takeaway", "paragraph", prose_words(self.takeaway))]
        out += [(f"caption {k + 1}", "paragraph", prose_words(c)) for k, c in enumerate(self.captions)]
        out += [(f"symbol {a}", "cell", prose_words(f"{a} {b}")) for a, b in self.symbols]
        chunks = [c for c in _BLOCK.split(self.extra) if prose_words(c)]
        out += [(f"extra block {k + 1}", "paragraph", prose_words(c)) for k, c in enumerate(chunks)]
        return out

    def counts(self) -> dict[str, int]:
        """Words per slot, for the page's word table (printed, not judged: length is not a fault)."""
        u = self.units()
        slot = lambda prefix: sum(w for s, _, w in u if s.startswith(prefix))  # noqa: E731
        parts = {k: slot(k) for k in ("lead", "symbol", "caption", "takeaway", "extra")}
        return {**parts, "total": sum(parts.values()), "densest": max((w for _, _, w in u), default=0)}

    def problems(self, budget: Budget) -> list[str]:
        cap = {"paragraph": budget.paragraph, "cell": budget.cell}
        return [f"{self.title}: {slot} has {w} words; the reference's longest {kind} is {cap[kind]}"
                for slot, kind, w in self.units() if w > cap[kind]]


class BudgetError(ValueError):
    """A section is denser than the reference, or the reference cannot be measured."""


def check_page(sections: Sequence[Section], budget: Budget | None) -> None:
    """Refuse the page if any slot is denser than the reference; with no reference, do nothing (the table says so)."""
    if budget is None:
        return
    problems = [p for s in sections for p in s.problems(budget)]
    if problems:
        msg = (f"Denser than the reference ({budget.reference}):\n  " + "\n  ".join(problems) + "\nRemedy: cut "
               "the slot to its claim, put numbers in hover or the companion file, show the idea in a panel. Splitting "
               "one long block into several passes only if each says one thing.")
        raise BudgetError(msg)


def word_table(sections: Sequence[Section], budget: Budget | None) -> str:
    """Prose words per section and slot, with the densest unit against the reference, printed at every build."""
    cols = ("lead", "symbol", "caption", "takeaway", "extra", "total", "densest")
    head = (f"reference {budget.reference}: longest paragraph {budget.paragraph}, cell {budget.cell}"
            if budget else "NO REFERENCE: density printed, not checked")
    rows = [head, f"{'section':<44}" + "".join(f"{c:>9}" for c in cols)]
    for s in sections:
        c = s.counts()
        rows.append(f"{s.title[:43]:<44}" + "".join(f"{c[k]:>9}" for k in cols))
    return "\n".join(rows)


# ---------------------------------------------------------------------------------------------------------------------
# The written page. The slot objects above never see body tables, mechanism text or plot text, which is how 700-word
# sections passed (10 Dec 2026), so the rendered HTML is measured too, and every threshold is read from the page the
# owner named as the standard, never typed ("Every demo is different", owner, 10 Dec 22:01).
# ---------------------------------------------------------------------------------------------------------------------

#: The template's prose slots; the builder sets data-slot="<slot>" on the element holding each prose block (a format fact).
SLOTS = ("lead", "caption", "step", "legend", "takeaway")
#: The slot an h3, h4 or h5 has without a data-slot (a format fact).
HEADING_SLOT = "heading"
#: What the text before the first <h2> is titled (a format fact).
OPENING = "(page opening)"
#: The id of the one element that carries a draft's banner: measure_page reads it as no prose, and publish strips it from the served copy
#: (a format fact, shared by both modules; explainer_publish.draft_banner writes the element).
BANNER_ID = "draft-banner"
#: A sentence that opens with "Because" (writing style: the claim first, then its cause): at the start of a block or after a full stop (a format fact).
_BECAUSE = re.compile(r"(?:^\s*|(?<=[.!?])\s+)Because\b")
#: HTML element names, all format facts: headings, the elements that each hold one prose block, and void elements.
_HEADINGS = frozenset({"h3", "h4", "h5"})
_TEXT_LINES = frozenset({"p", "li"}) | _HEADINGS
_BLOCKS = frozenset({"p", "li", "dd", "dt", "figcaption", "div", "blockquote", "pre"}) | _HEADINGS
_VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"})
_NEVER_SHOWN = frozenset({"script", "style", "template", "noscript", "title"})  # title: the browser tab's text, not the page's
_DRAWING = frozenset({"path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "image", "use"})
_TITLES = frozenset({"h1", "h6"})
_CONTROLS = frozenset({"label", "button", "output", "select", "option", "textarea"})  # a control's own text: read as the control, not prose
_CELLS = frozenset({"td", "th", "caption"})
#: Inside a fold, text between any two of these tags is one prose block, whatever its tag (a format fact: HTML block structure).
_FOLD_BREAKS = _BLOCKS | frozenset({"summary", "td", "th", "tr", "caption", "ul", "ol", "table", "details"})
#: KaTeX writes each formula as MathML and as aria-hidden glyph spans, all maths, not prose; a katex-display is display maths
#: (a format fact: KaTeX's class names).
_MATHS_CLASSES = frozenset({"katex", "katex-html", "katex-mathml", "katex-display"})
_MATHS_DISPLAY = "katex-display"
#: Plotly layout keys that hold controls and defaults, not text a reader sees with nothing moved (a format fact).
_PLOT_CONTROLS = frozenset({"updatemenus", "sliders", "template"})
#: How a figure is drawn by a Plotly page: Plotly.newPlot("<div id>", data, layout, ...) (a format fact).
_NEW_PLOT = re.compile(r"""Plotly\.newPlot\(\s*(["'])(?P<id>[^"']+)\1\s*,\s*""")
_SEPARATOR = re.compile(r"\s*,\s*")
#: Characters of a block shown in a message (a display choice, not a threshold).
_START = 60
#: Joins the text nodes of a block so that each node is counted by itself: x<sub>1</sub> is two words, the count the adjudicated
#: runs (10 Dec 2026) and the standard are measured with (a format fact: NUL is not in any word).
_NODE = "\x00"


@dataclass(frozen=True)
class Block:
    """One visible prose block: the text of a p, li, dd, dt, figcaption, heading or a div's direct text."""

    slot: str | None  # data-slot of the nearest ancestor; None if none; h3, h4 and h5 are HEADING_SLOT
    words: int
    start: str  # its first characters, for messages


@dataclass(frozen=True)
class WrittenSection:
    """What a reader sees of one <h2> section with nothing moved, hovered or unfolded. The `_starts` fields are for messages."""

    title: str
    blocks: list[Block]
    cells: list[int]  # words per visible table cell
    runs: list[int]  # unbroken visible prose runs, words
    figures: int  # shown figures: a drawn Plotly div, an <svg> with a drawing child, an <img> with a src, a <canvas>
    tables: int  # tables with at least one non-empty cell
    equations: int  # non-empty display maths
    figure_text: list[int]  # words per plot text item shown with nothing moved (titles, annotations, legend names, svg text)
    folded: int  # words inside <details>, summary included
    cell_starts: list[str] = field(default_factory=list)
    figure_text_starts: list[str] = field(default_factory=list)
    run_starts: list[str] = field(default_factory=list)
    semicolons: list[str] = field(default_factory=list)  # where a semicolon stands in shown text
    because: list[str] = field(default_factory=list)  # where a sentence opens with "Because" in shown text
    fold_blocks: list[int] = field(default_factory=list)  # words per prose block inside a fold, maths excluded
    fold_starts: list[str] = field(default_factory=list)
    id: str = ""  # the <h2>'s own
    figure_first: bool = False  # a figure is shown before any display equation
    texts: list[str] = field(default_factory=list)  # every shown text but the title: prose, cells, figure text, the words of an equation


class _Mode(StrEnum):
    """What the element being read is, when its contents are not ordinary prose."""

    HIDDEN = "hidden"
    FOLD = "fold"
    TABLE = "table"
    SVG = "svg"
    PLOTLY = "plotly"
    CANVAS = "canvas"
    TITLE = "title"
    IGNORED = "ignored"


class _Role(StrEnum):
    """What an open element is for the reader's bookkeeping."""

    MODE = "mode"
    CELL = "cell"
    SVG_TEXT = "svg_text"
    MATH = "math"
    BLOCK = "block"


@dataclass
class _Open:
    tag: str
    slot: str | None
    role: _Role | None = None


@dataclass
class _Tally:
    """The section being read."""

    title: str = ""
    blocks: list[Block] = field(default_factory=list)
    cells: list[int] = field(default_factory=list)
    cell_starts: list[str] = field(default_factory=list)
    runs: list[int] = field(default_factory=list)
    run_starts: list[str] = field(default_factory=list)
    run: int = 0
    run_start: str = ""
    figures: int = 0
    tables: int = 0
    equations: int = 0
    figure_text: list[int] = field(default_factory=list)
    figure_text_starts: list[str] = field(default_factory=list)
    folded: int = 0
    semicolons: list[str] = field(default_factory=list)
    because: list[str] = field(default_factory=list)
    fold_blocks: list[int] = field(default_factory=list)
    fold_starts: list[str] = field(default_factory=list)
    id: str = ""
    figure_first: bool = False
    texts: list[str] = field(default_factory=list)

    def empty(self) -> bool:
        return not (self.blocks or self.cells or self.figures or self.tables or self.equations or self.figure_text or self.folded)

    def freeze(self) -> WrittenSection:
        return WrittenSection(self.title, self.blocks, self.cells, self.runs, self.figures, self.tables, self.equations, self.figure_text, self.folded,
                              self.cell_starts, self.figure_text_starts, self.run_starts, self.semicolons, self.because, self.fold_blocks, self.fold_starts,
                              self.id, self.figure_first, self.texts)

    def draw(self) -> None:
        """Count a shown figure, and note whether it stands above every display equation."""
        self.figures += 1
        self.meet()

    def meet(self) -> None:
        """Note whether a drawing stands above every display equation."""
        self.figure_first = self.figure_first or not self.equations

    def show(self, text: str, where: str) -> None:
        """Keep a shown text, and note where it breaks the writing style: a semicolon, or a sentence that opens with "Because"."""
        self.texts.append(text)
        if ";" in text:
            self.semicolons.append(where)
        if _BECAUSE.search(text):
            self.because.append(where)


def _words(text: str) -> int:
    return len(_WORD.findall(text))


def _start(text: str) -> str:
    return " ".join(text.split())[:_START]


def title_text(node: object) -> str | None:
    """The text of a Plotly title, which is a string or {"text": ...}."""
    if isinstance(node, str):
        return node
    return node.get("text") if isinstance(node, dict) and isinstance(node.get("text"), str) else None


def _layout_texts(node: object, out: list[str]) -> None:
    """Every title and annotation text in a Plotly layout, controls and the template left out."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key in _PLOT_CONTROLS:
                continue
            if key == "title" and (title := title_text(value)):
                out.append(title)
            elif key == "annotations" and isinstance(value, list):
                out += [a["text"] for a in value if isinstance(a, dict) and isinstance(a.get("text"), str)]
            _layout_texts(value, out)
    elif isinstance(node, list):
        for item in node:
            _layout_texts(item, out)


def _plot_items(data: object, layout: object) -> list[str]:
    """The text a Plotly figure shows with nothing moved: plot and axis titles, annotations, legend names. Hover text is not read."""
    out: list[str] = []
    _layout_texts(layout, out)
    legend_on = not (isinstance(layout, dict) and layout.get("showlegend") is False)
    for trace in data if isinstance(data, list) and legend_on else []:
        if isinstance(trace, dict) and trace.get("showlegend") is not False and isinstance(trace.get("name"), str):
            out.append(trace["name"])
    return out


def plot_texts(page_html: str) -> dict[str, list[str]]:
    """The shown text of each figure the page draws, by the id of its div: from the JSON of every Plotly.newPlot call."""
    decoder = json.JSONDecoder()
    out: dict[str, list[str]] = {}
    for call in _NEW_PLOT.finditer(page_html):
        try:
            data, end = decoder.raw_decode(page_html, call.end())
            sep = _SEPARATOR.match(page_html, end)
            layout = decoder.raw_decode(page_html, sep.end())[0] if sep else {}
        except ValueError as e:
            msg = f"cannot read the Plotly call for '{call['id']}' (near character {call.end()}): write its data and layout as JSON, as Plotly's own HTML export does"
            raise BudgetError(msg) from e
        out.setdefault(call["id"], []).extend(_plot_items(data, layout))
    return out


class _PageReader(HTMLParser):
    """Reads a rendered page into one tally per <h2> section: only what a reader sees with nothing moved, hovered or unfolded counts as prose."""

    def __init__(self, plots: dict[str, list[str]]) -> None:
        super().__init__(convert_charrefs=True)
        self._plots = plots
        self.done: list[WrittenSection] = []
        self._sec = _Tally(title=OPENING)
        self._stack: list[_Open] = []
        self._mode: _Mode | None = None
        self._chunks: list[str] = []  # the prose block being read
        self._fold_chunks: list[str] = []  # the prose block being read inside a fold
        self._slot: str | None = None
        self._cell: list[str] | None = None
        self._cell_seen = False  # the table being read has a non-empty cell
        self._svg_drawn = False
        self._svg_text: list[str] | None = None
        self._svg_texts: list[str] = []
        self._plot_id = ""
        self._title: list[str] = []
        self._id = ""
        self._math_depth = 0
        self._math_block = False
        self._math_text = False

    # -- tallying -------------------------------------------------------------------------------------------------
    def _flush(self) -> None:
        """End the prose block being read: its words join the running prose run."""
        text, self._chunks = _MATHS.sub(" ", _NODE.join(self._chunks)), []
        n = _words(text)
        if not n:
            return
        text = text.replace(_NODE, "")
        sec, start = self._sec, _start(text)
        sec.blocks.append(Block(self._slot, n, start))
        if not sec.run:
            sec.run_start = start
        sec.run += n
        sec.show(text, f"prose block '{start}'")

    def _flush_fold(self) -> None:
        """End the prose block being read inside a fold: its words join the section's folded words and are held to the standard's longest fold entry."""
        text, self._fold_chunks = _MATHS.sub(" ", _NODE.join(self._fold_chunks)), []
        n = _words(text)
        if n:
            self._sec.folded += n
            self._sec.fold_blocks.append(n)
            self._sec.fold_starts.append(_start(text.replace(_NODE, "")))

    def _break(self) -> None:
        """A shown thing: the prose before it is one run, the prose after it the next."""
        self._flush()
        sec = self._sec
        if sec.run:
            sec.runs.append(sec.run)
            sec.run_starts.append(sec.run_start)
            sec.run = 0

    def _close_section(self) -> None:
        self._break()
        if self._sec.title != OPENING or not self._sec.empty():
            self.done.append(self._sec.freeze())

    def _add_figure_text(self, text: str, words: int) -> None:
        if words:
            self._sec.figure_text.append(words)
            self._sec.figure_text_starts.append(_start(text))
            self._sec.show(text, f"figure text '{_start(text)}'")

    def _slot_here(self) -> str | None:
        for open_ in reversed(self._stack):
            if open_.tag in _HEADINGS:
                return HEADING_SLOT
            if open_.slot:
                return open_.slot
        return None

    # -- parser events --------------------------------------------------------------------------------------------
    def _mode_of(self, tag: str, attrs: dict[str, str | None]) -> _Mode | None:
        hidden = "hidden" in attrs or "display:none" in (attrs.get("style") or "").replace(" ", "").lower() or attrs.get("id") == BANNER_ID
        if hidden or tag in _NEVER_SHOWN:
            return _Mode.HIDDEN
        modes = {"details": _Mode.FOLD, "table": _Mode.TABLE, "svg": _Mode.SVG, "canvas": _Mode.CANVAS, "h2": _Mode.TITLE}
        if tag in modes:
            return modes[tag]
        if tag in _TITLES or tag in _CONTROLS:
            return _Mode.IGNORED
        return _Mode.PLOTLY if tag == "div" and attrs.get("id") in self._plots else None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag in _VOID:
            self._void(tag, a)
            return
        entry = _Open(tag, a.get("data-slot"))
        self._stack.append(entry)
        classes = (a.get("class") or "").split()
        maths = tag == "math" or a.get("aria-hidden") == "true" or not _MATHS_CLASSES.isdisjoint(classes)
        if maths or self._math_depth:
            if maths:
                entry.role = _Role.MATH
                if not self._math_depth:
                    block = tag == "math" and (a.get("display") or "").lower() == "block"
                    self._math_block, self._math_text = block or _MATHS_DISPLAY in classes, False
                self._math_depth += 1
        elif self._mode is not None:
            self._start_inside(entry, a)
        elif (mode := self._mode_of(tag, a)) is not None:
            self._mode, entry.role = mode, _Role.MODE
            self._enter(mode, a)
        elif tag in _BLOCKS:
            self._flush()
            entry.role = _Role.BLOCK

    def _enter(self, mode: _Mode, attrs: dict[str, str | None]) -> None:
        if mode is _Mode.TITLE:
            self._close_section()
            self._title, self._id = [], attrs.get("id") or ""
        elif mode is _Mode.PLOTLY:
            self._plot_id = attrs.get("id") or ""
        elif mode is _Mode.SVG:
            self._svg_drawn, self._svg_text, self._svg_texts = False, None, []
        elif mode is _Mode.TABLE:
            self._cell, self._cell_seen = None, False
        if mode in (_Mode.PLOTLY, _Mode.SVG, _Mode.TABLE, _Mode.CANVAS):
            self._flush()

    def _start_inside(self, entry: _Open, attrs: dict[str, str | None]) -> None:
        if self._mode is _Mode.FOLD and entry.tag in _FOLD_BREAKS:
            self._flush_fold()
        if self._mode is _Mode.SVG:
            self._svg_drawn = self._svg_drawn or entry.tag in _DRAWING
            if entry.tag == "text" and self._svg_text is None:
                self._svg_text, entry.role = [], _Role.SVG_TEXT
        elif self._mode is _Mode.TABLE and entry.tag in _CELLS and self._cell is None:
            self._cell, entry.role = [], _Role.CELL
        elif self._mode is _Mode.TABLE and self._mode_of(entry.tag, attrs) in (_Mode.SVG, _Mode.CANVAS, _Mode.PLOTLY):
            self._sec.meet()  # the table is what is counted

    def _void(self, tag: str, attrs: dict[str, str | None]) -> None:
        if self._math_depth:
            return
        image = tag == "img" and attrs.get("src") and self._mode_of(tag, attrs) is not _Mode.HIDDEN
        if self._mode is None:
            if image:
                self._sec.draw()
                self._break()
            elif tag == "input" and (attrs.get("type") or "").lower() == "range":
                self._break()  # a step control: what is on the page changes when it moves
            elif tag == "br":
                self._chunks.append(" ")
        elif image and self._mode is _Mode.TABLE:
            self._sec.meet()
        elif tag == "br":
            for sink in (self._cell, self._svg_text):
                if sink is not None:
                    sink.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in _VOID:
            return
        at = next((i for i in range(len(self._stack) - 1, -1, -1) if self._stack[i].tag == tag), None)
        if at is None:
            return
        closing, self._stack = self._stack[at:], self._stack[:at]
        for entry in reversed(closing):
            self._close(entry)

    def _close(self, entry: _Open) -> None:
        if self._mode is _Mode.FOLD and entry.tag in _FOLD_BREAKS:
            self._flush_fold()
        if entry.role is _Role.MATH:
            self._math_depth -= 1
            if not self._math_depth and self._mode in (None, _Mode.TABLE) and self._math_block and self._math_text:
                self._sec.equations += 1
                self._break()
        elif entry.role is _Role.BLOCK:
            self._flush()
        elif entry.role is _Role.CELL:
            self._end_cell()
        elif entry.role is _Role.SVG_TEXT and self._svg_text is not None:
            self._svg_texts.append(" ".join(self._svg_text))
            self._svg_text = None
        elif entry.role is _Role.MODE:
            self._exit(self._mode)
            self._mode = None

    def _end_cell(self) -> None:
        text, self._cell = _MATHS.sub(" ", _NODE.join(self._cell or [])), None
        n = _words(text)
        text = text.replace(_NODE, "")
        if n:
            self._cell_seen = True
            self._sec.cells.append(n)
            self._sec.cell_starts.append(_start(text))
            self._sec.show(text, f"table cell '{_start(text)}'")

    def _exit(self, mode: _Mode | None) -> None:
        sec = self._sec
        if mode is _Mode.TITLE:
            self._sec = _Tally(title=" ".join("".join(self._title).split()), id=self._id)
        elif mode is _Mode.PLOTLY:
            sec.draw()
            for text in self._plots[self._plot_id]:
                self._add_figure_text(text, prose_words(text))
            self._break()
        elif mode is _Mode.CANVAS:
            sec.draw()
            self._break()
        elif mode is _Mode.SVG and self._svg_drawn:
            if not any(self._svg_texts) and next((o.tag for o in reversed(self._stack) if o.tag in _BLOCKS), None) in _TEXT_LINES:
                sec.figures += 1  # an icon, a drawing without words in a line of text, comes before no equation
            else:
                sec.draw()
            for text in self._svg_texts:
                self._add_figure_text(text, _words(text))
            self._break()
        elif mode is _Mode.TABLE and self._cell_seen:
            sec.tables += 1
            self._break()

    def handle_data(self, data: str) -> None:
        if self._math_depth:
            self._math_text = self._math_text or bool(data.strip())
            if self._stack[-1].tag == "mtext" and self._mode in (None, _Mode.TABLE):
                self._sec.texts.append(data)
        elif self._mode is None:
            if not self._chunks:
                self._slot = self._slot_here()
            self._chunks.append(data)
        elif self._mode is _Mode.FOLD:
            self._fold_chunks.append(data)
        elif self._mode is _Mode.IGNORED:
            self._sec.texts.append(data)  # a control's label is no prose, and it is read
        elif self._mode is _Mode.TITLE:
            self._title.append(data)
        elif self._mode is _Mode.TABLE and self._cell is not None:
            self._cell.append(data)
        elif self._mode is _Mode.SVG and self._svg_text is not None:
            self._svg_text.append(data)

    def finish(self) -> list[WrittenSection]:
        self.close()
        self._stack.clear()
        if self._mode is _Mode.FOLD:
            self._flush_fold()
        self._close_section()
        return self.done


def measure_page(page_html: str) -> list[WrittenSection]:
    """Measure the written page, one entry per <h2> section (and the text before the first one, if any, as "(page opening)")."""
    reader = _PageReader(plot_texts(page_html))
    reader.feed(page_html)
    return reader.finish()


@dataclass(frozen=True)
class Standard:
    """The longest prose block, table cell, unbroken prose run and fold entry of the page the owner named as the standard, in words."""

    paragraph: int
    cell: int
    run: int
    page: str
    fold: int = 0  # the longest prose block inside a fold; 0 when the standard has no fold (the paragraph bar then holds)

    @property
    def fold_entry(self) -> int:
        """The bar for a prose block inside a fold: the standard's longest fold entry, or its longest paragraph when it has no fold."""
        return self.fold or self.paragraph

    @classmethod
    def from_page(cls, path: Path) -> Standard:
        """Measure the standard page: an .html page by `measure_page`, any other format by density.lua with its maths removed (run = paragraph)."""
        path = Path(path)
        if not path.exists():
            msg = f"the standard page {path} does not exist: record the page the owner named as the standard, with their words, in the agreement file"
            raise BudgetError(msg)
        if path.suffix.lower() not in {".html", ".htm"}:
            with tempfile.TemporaryDirectory() as tmp:
                bare = Path(tmp) / path.name
                bare.write_text(_MATHS.sub(" ", path.read_text()))
                budget = Budget.from_reference(bare)
            return cls(budget.paragraph, budget.cell, budget.paragraph, path.name)  # no fold is measured: fold_entry is the paragraph
        sections = measure_page(path.read_text())
        standard = cls(max((b.words for s in sections for b in s.blocks), default=0), max((c for s in sections for c in s.cells), default=0),
                       max((r for s in sections for r in s.runs), default=0), path.name, max((n for s in sections for n in s.fold_blocks), default=0))
        if not standard.paragraph:
            msg = f"the standard page {path} has no visible prose to measure: give the rendered page the owner named"
            raise BudgetError(msg)
        return standard


_REMEDY = ("Remedy: cut the block to its claim; numbers to hover or the section's Numbers and provenance fold; split a wall only where a figure, "
           "table or equation shows the next step.")


def _section_problems(s: WrittenSection, standard: Standard) -> list[str]:
    known = {*SLOTS, HEADING_SLOT}
    count = lambda slot: sum(b.slot == slot for b in s.blocks)  # noqa: E731
    shown = s.figures + s.tables + s.equations
    out = [f"{s.title}: prose with no slot ({b.words} words): '{b.start}'" for b in s.blocks if b.slot is None]
    out += [f"{s.title}: unknown slot '{b.slot}' (the slots are {', '.join(SLOTS)}): '{b.start}'" for b in s.blocks if b.slot not in known | {None}]
    out += [f"{s.title}: {count(slot)} {slot} blocks, at most one" for slot in ("lead", "takeaway") if count(slot) > 1]
    if count("caption") > shown:
        out.append(f"{s.title}: {count('caption')} captions for {s.figures} figures, {s.tables} tables and {s.equations} equations: at most one each")
    out += [f"{s.title}: {b.slot or 'prose'} block of {b.words} words, the standard's longest paragraph is {standard.paragraph}: '{b.start}'"
            for b in s.blocks if b.words > standard.paragraph]
    out += [f"{s.title}: figure text of {n} words, the standard's longest paragraph is {standard.paragraph}: '{t}'"
            for n, t in zip(s.figure_text, s.figure_text_starts, strict=True) if n > standard.paragraph]
    out += [f"{s.title}: table cell of {n} words, the standard's longest cell is {standard.cell}: '{t}'"
            for n, t in zip(s.cells, s.cell_starts, strict=True) if n > standard.cell]
    out += [f"{s.title}: folded block of {n} words, the standard's longest fold entry is {standard.fold_entry}: '{t}'"
            for n, t in zip(s.fold_blocks, s.fold_starts, strict=True) if n > standard.fold_entry]
    out += [f"{s.title}: unbroken run of {n} words, the standard's longest run is {standard.run}, from '{t}'"
            for n, t in zip(s.runs, s.run_starts, strict=True) if n > standard.run]
    out += [f"{s.title}: semicolon in {where} (writing style: no semicolons)" for where in s.semicolons]
    return out + [f'{s.title}: sentence opens with "Because" in {where} (writing style: the claim first, then its cause)' for where in s.because]


def check_written(page_html: str, standard: Standard) -> list[WrittenSection]:
    """Refuse the written page unless its prose is slotted, no denser than the standard and not a wall; returns the measures for the build to print."""
    sections = measure_page(page_html)
    problems = [p for s in sections for p in _section_problems(s, standard)]
    if problems:
        raise BudgetError(f"The written page breaks the standard ({standard.page}):\n  " + "\n  ".join(problems) + "\n" + _REMEDY)
    return sections


def written_table(sections: Sequence[WrittenSection], standard: Standard) -> str:
    """Words per section by kind, the longest unbroken run and the points `check_written` refuses there (any kind: length, slot, style): printed, refuses nothing."""
    cols = ("prose", "table", "fig text", "folded", "run", "refused")
    rows = [f"standard {standard.page}: longest paragraph {standard.paragraph}, cell {standard.cell}, run {standard.run}, fold entry {standard.fold_entry}",
            f"{'section':<44}" + "".join(f"{c:>9}" for c in cols)]
    for s in sections:
        refused = len(_section_problems(s, standard))  # the check's own rule, so the table never shows 0 for a section the build refuses
        values = (sum(b.words for b in s.blocks), sum(s.cells), sum(s.figure_text), s.folded, max(s.runs, default=0), refused)
        rows.append(f"{s.title[:43]:<44}" + "".join(f"{v:>9}" for v in values))
    return "\n".join(rows)
