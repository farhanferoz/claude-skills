#!/usr/bin/env python3
"""Checks a Markdown note must pass before an owner reads it in Obsidian.

Why (owner, 2026-11-29, after about an hour lost on notes that looked broken in Obsidian: "How can you ensure that
this won't ever happen again?"): Obsidian shows every single newline as a line break, so a hard-wrapped paragraph
reads as a ragged column; it shows a ```math fence as grey code, not as an equation; a relative link to a moved file
opens nothing; and a figure drawn wide with small fonts is scaled down until its labels cannot be read. Each check
here finds one of those, with the line it is on.

The maths checks (owner, 2026-12-20, of seven notes posted as GitHub issues: "First thing I see and I find a problem";
"the maths looks so ugly"; "this has to be a generic fix"): the rule "every symbol is defined" stood in five written
standards and no note was ever held to it, and GitHub's renderer reports a formula as maths that its page then refuses
to draw. `undrawable_maths` finds what GitHub's page will not draw, `unreadable_maths` what a reader cannot follow.

The picture check (owner, 2026-12-22, of a page with two figures followed by four sections of tables: "is this our
standard?"): the standard itself said "a figure or a table". `unpictured_results` finds each section that gives its
numbers before any picture of them. It does not see whether the picture shows those numbers.

The form check (2026-12-24: a note with 20 tables, a table of symbols and headings that were questions was not read): `unread_form` finds a heading that is a question, more tables than anybody reads, and a table of symbols. A
symbol is explained in words where it stands. What a posted note already has may stay. `first_person` (2026-12-26) finds "we" and "our".

Used by every caller below, so each rule exists once:
  * note_format_guard.sh (PreToolUse, Write|Edit): hard wraps and math fences in the text being written;
  * note_handover_guard.sh (Stop): every check on each vault note a reply names, plus the Obsidian link rule;
  * results-note's publish_issue.py: both maths checks, the picture check and the form check on every note posted as an issue;
  * agreed_list.py (where installed): the picture check on a note handed to its owner;
  * writing_style_guard.py (PreToolUse, where installed): `undrawable_maths` on any text a `gh` command posts;
  * this file as a command: `python3 note_check.py NOTE.md [...]` before handing a note over (exit 1 on a finding).

The figure check needs numpy, scipy and pillow. Without them it raises FigureCheckUnavailable, which the callers
report as "figures not checked", never as a pass.
"""
from __future__ import annotations

import argparse
import itertools
import os
import re
import sys
import urllib.parse
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

# Display assumptions, settable per call and on the command line. Defaults are the owner's stated reading conditions
# (29 Nov 2026: text no smaller than about 10 pt on a page about 800 px wide).
DEFAULT_PAGE_WIDTH_PX = 800
DEFAULT_MIN_TEXT_PT = 10.0
# Facts, not settings: a CSS pixel is 0.75 pt; in DejaVu Sans (matplotlib's default font) the cap and digit height
# is 0.729 of the font size and the x-height 0.547; most sans fonts lie within a few per cent of both.
PT_PER_CSS_PX = 0.75
CAP_HEIGHT_PER_EM = 0.729
X_HEIGHT_PER_EM = 0.547
FIGURE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp")
# Longest formula left inside a sentence, in drawn symbols. Measured 2026-12-20: of 199 formulas inside sentences in the ten
# notes the owner had accepted, two are longer; the note they called ugly had eight.
DEFAULT_MAX_INLINE = 20
# How many numbers make a section one of results: in the cells of its tables, or in its sentences. Measured 2026-12-22 on 32 posted notes and
# the refused page: its four sections hold 6 to 21 in tables; sentences without a table hold 8 at most, in limits and proposals.
DEFAULT_TABLE_NUMBERS = 3
DEFAULT_PROSE_NUMBERS = 10
# How many tables a note may have, those of a worked example included (2026-12-24: a note with 20 went unread). The full numbers go into a data file that the note links.
DEFAULT_MAX_TABLES = 3
MAX_REPORTED = 8  # findings listed per kind; the count is always given in full
# Facts of the glyph-detection method (smallest_text_px), calibrated on matplotlib renders of known font sizes.
INK_CONTRAST = 96          # grey levels below the local background that count as ink; anti-aliased edges fall below
LOCAL_BACKGROUND_PX = 25   # window for the local background: wider than a glyph stroke, narrower than a table cell
GLYPH_MIN_PX = 4           # glyphs shorter than this are dots, ticks or noise
GLYPH_MAX_PX = 120         # taller components are plot marks, not characters
GLYPH_MAX_ASPECT = 1.6     # widest character (m, W) over its height
GLYPH_MIN_FILL = 0.12      # ink share of a glyph's box; thinner shapes are lines or frames
GLYPH_MAX_FILL = 0.9       # fuller shapes are markers or filled patches
GLYPHS_PER_LINE = 3        # a text line needs this many glyphs on one baseline
MIXED_LINE_RATIO = 1.25    # tallest over shortest glyph of a line holding capitals or ascenders and x-height letters
PUNCTUATION_SHARE = 0.5    # glyphs under this share of a line's tallest are punctuation (x-height/cap 0.75)


class Kind(StrEnum):
    HARD_WRAP = "hard-wrap"
    MATH_FENCE = "math-fence"
    DEAD_LINK = "dead-link"
    SMALL_FIGURE_TEXT = "small-figure-text"
    UNDRAWN_MATHS = "maths-github-will-not-draw"
    JOINED_EQUATIONS = "two-equations-in-one-display"
    LONG_INLINE = "long-formula-in-a-sentence"
    UNDEFINED_SYMBOL = "undefined-symbol"
    UNPICTURED_RESULT = "results-without-a-picture"
    QUESTION_HEADING = "heading-that-is-a-question"
    TOO_MANY_TABLES = "more-tables-than-anybody-reads"
    FIRST_PERSON = "first-person"
    SYMBOL_TABLE = "table-of-symbols"


@dataclass(frozen=True)
class Finding:
    kind: Kind
    line: int  # 1-based line of the note; 0 when the finding is about a figure file as a whole
    detail: str


class FigureCheckUnavailable(RuntimeError):
    """numpy, scipy or pillow is missing, so figure text was not measured."""


# A line that starts a Markdown block of its own, so it never continues the paragraph above it.
_BLOCK_START = re.compile(
    r"^\s*(?:#|\||>|<|!\[|\$\$|```|~~~|(?:-{3,}|\*{3,}|_{3,}|={3,})\s*$|[-*+]\s|\d+[.)]\s|\[\^?[^\]]*\]:"
    r"|\*\*[^*\n]+:\*\*)")
# A previous line that is itself a block of its own (heading, table, HTML, display maths, rule).
_SELF_CONTAINED = re.compile(r"^\s*(?:#|\||<|\$\$|-{3,}\s*$)")
# A line ending that closes a sentence or an item, so a following line is a deliberate new line, not a wrap.
_TERMINAL = re.compile(r"(?:[.!?:;)\]`*]|-->|\$\$)\s*$")


def _prose_lines(text: str) -> Iterator[tuple[int, str]]:
    """(1-based number, line) for each line outside front matter, code fences and $$ blocks; blank lines included
    so callers see paragraph breaks; a fence or $$ delimiter is yielded as a blank line."""
    lines = text.split("\n")
    fence = math = front = False
    for i, line in enumerate(lines, 1):
        s = line.strip()
        if i == 1 and s == "---":
            front = True
            yield i, ""
            continue
        if front:
            front = s != "---"
            yield i, ""
            continue
        if s.startswith(("```", "~~~")):
            fence = not fence
            yield i, ""
            continue
        if s == "$$":
            math = not math
            yield i, ""
            continue
        yield i, "" if (fence or math) else line


def hard_wraps(text: str) -> list[Finding]:
    """Lines that continue the paragraph above them after a line that does not end a sentence: a hard wrap.

    A line ending in two spaces, a backslash or <br> is an intended break; a line that starts a block (heading,
    list item, table, quote, HTML, image, display maths, footnote, a bold 'Label:') is never a continuation.
    """
    found: list[Finding] = []
    prev: str | None = None
    for n, line in _prose_lines(text):
        if not line.strip():
            prev = None
            continue
        if (prev is not None and not _BLOCK_START.match(line) and not _SELF_CONTAINED.match(prev)
                and not prev.endswith(("  ", "\\")) and not prev.rstrip().endswith("<br>")
                and not _TERMINAL.search(prev)):
            found.append(Finding(Kind.HARD_WRAP, n, "continues line %d: '...%s' / '%s...'"
                                 % (n - 1, prev.rstrip()[-40:], line.strip()[:40])))
        prev = line
    return found


def unwrap(text: str) -> str:
    """The text with every hard wrap joined: each paragraph and list item on one line (for GitHub and Obsidian, which show
    every newline inside a paragraph as a break). Unlike hard_wraps, a line ending a sentence is joined too; blocks
    (headings, tables, list items, quotes, HTML, images, fences, display maths) and intended breaks are kept."""
    lines = text.split("\n")
    out: list[str] = []
    joinable = False  # the last line written is prose that a following continuation line may join
    for (_, prose), line in zip(_prose_lines(text), lines, strict=True):
        if not prose.strip():
            out.append(line)
            joinable = False
            continue
        if joinable and not _BLOCK_START.match(line):
            out[-1] = out[-1].rstrip() + " " + line.strip()
        else:
            out.append(line)
        last = out[-1]
        joinable = not (_SELF_CONTAINED.match(last) or last.endswith(("  ", "\\")) or last.rstrip().endswith("<br>"))
    return "\n".join(out)


def math_fences(text: str) -> list[Finding]:
    """```math fences: GitHub renders them as equations, Obsidian as grey code. Use $$ ... $$ on their own lines."""
    return [Finding(Kind.MATH_FENCE, n, "```math fence; write the equation between $$ lines")
            for n, line in enumerate(text.split("\n"), 1) if re.match(r"^\s*```\s*math\b", line)]


def vault_root(path: str) -> str | None:
    """The nearest folder at or above `path` holding .obsidian/, i.e. the Obsidian vault the note is in."""
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.isdir(os.path.join(d, ".obsidian")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def obsidian_link(path: str) -> str | None:
    """obsidian://open?vault=<vault folder name>&file=<vault-relative path, no .md>, or None outside a vault."""
    root = vault_root(path)
    if root is None:
        return None
    rel = os.path.relpath(os.path.abspath(path), root)
    rel = rel[:-3] if rel.endswith(".md") else rel
    return "obsidian://open?vault=%s&file=%s" % (urllib.parse.quote(os.path.basename(root), safe=""),
                                                 urllib.parse.quote(rel, safe=""))


_MD_LINK = re.compile(r"(!?)\[(?:[^\[\]]|\[[^\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
_WIKI_LINK = re.compile(r"(!?)\[\[([^\]|#^]+)(?:[#^][^\]|]*)?(?:\|[^\]]*)?\]\]")
_IMG_TAG = re.compile(r"<img\b[^>]*\bsrc=[\"']([^\"']+)[\"']", re.IGNORECASE)
_EXTERNAL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#)", re.IGNORECASE)


def _link_lines(text: str) -> Iterator[tuple[int, str]]:
    """Prose lines with inline code spans blanked, so links shown as code are not followed."""
    for n, line in _prose_lines(text):
        if line:
            yield n, re.sub(r"`[^`]*`", "", line)


def _resolve(note_dir: str, target: str) -> str:
    target = urllib.parse.unquote(target.split("#", 1)[0])
    if target.startswith("file://"):
        return target[len("file://"):]
    return target if os.path.isabs(target) else os.path.normpath(os.path.join(note_dir, target))


def _vault_names(root: str) -> set[str]:
    names: set[str] = set()
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        for f in files:
            names.add(f)
            names.add(os.path.relpath(os.path.join(d, f), root))
    return names


def links(path: str, text: str) -> Iterator[tuple[int, bool, str, str | None]]:
    """(line, is_embed, target as written, resolved path or None when it does not resolve) for every local link."""
    note_dir = os.path.dirname(os.path.abspath(path))
    root = vault_root(path)
    names: set[str] | None = None
    for n, line in _link_lines(text):
        for m in _MD_LINK.finditer(line):
            target = m.group(2)
            if _EXTERNAL.match(target) and not target.startswith("file://"):
                continue
            resolved = _resolve(note_dir, target)
            yield n, m.group(1) == "!", target, resolved if os.path.exists(resolved) else None
        for m in _IMG_TAG.finditer(line):
            target = m.group(1)
            if _EXTERNAL.match(target):
                continue
            resolved = _resolve(note_dir, target)
            yield n, True, target, resolved if os.path.exists(resolved) else None
        for m in _WIKI_LINK.finditer(line):
            name = m.group(2).strip()
            # Obsidian resolves a wikilink by name anywhere in the vault, or by a vault-relative path.
            candidates = [os.path.join(note_dir, name), os.path.join(note_dir, name + ".md")]
            if root:
                candidates += [os.path.join(root, name), os.path.join(root, name + ".md")]
            hit = next((c for c in candidates if os.path.exists(c)), None)
            if hit is None and root:
                names = _vault_names(root) if names is None else names
                if name in names or name + ".md" in names:
                    hit = name
            yield n, m.group(1) == "!", name, hit


def dead_links(path: str, text: str) -> list[Finding]:
    """Local links and embeds whose target does not exist."""
    return [Finding(Kind.DEAD_LINK, n, "%s to '%s' points at nothing" % ("embed" if embed else "link", target))
            for n, embed, target, resolved in links(path, text) if resolved is None]


def smallest_text_px(image_path: str) -> float | None:
    """Estimated font size in image pixels (one em) of the smallest horizontal text line, or None if no text found.

    Method: ink pixels (luminance well below the lightest pixel near them) are split into 8-connected components;
    a component is a glyph candidate when its size and shape are those of a character. Candidates are grouped into
    text lines: same bottom edge within 1 px and horizontal gaps under one glyph height; a line needs 3 glyphs. A
    line's em is its cap height over CAP_HEIGHT_PER_EM, or its x-height over X_HEIGHT_PER_EM for a lowercase-only
    line (see the loop below). Rotated labels form no horizontal line and are not measured.
    """
    try:
        import numpy as np
        from PIL import Image
        from scipy import ndimage
    except ImportError as exc:
        msg = "figure text check needs numpy, scipy and pillow: %s" % exc
        raise FigureCheckUnavailable(msg) from exc
    img = Image.open(image_path)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        img = Image.alpha_composite(bg, img)
    gray = np.asarray(img.convert("L"), dtype=np.float32)
    # Dark text against its LOCAL background (the lightest pixel nearby), so labels inside coloured cells count.
    background = ndimage.maximum_filter(gray, size=LOCAL_BACKGROUND_PX)
    ink = background - gray > INK_CONTRAST
    labels, count = ndimage.label(ink, structure=np.ones((3, 3), dtype=bool))
    if count == 0:
        return None
    boxes = ndimage.find_objects(labels)
    areas = ndimage.sum_labels(ink, labels, index=np.arange(1, count + 1))
    glyphs = []
    for box, area in zip(boxes, areas, strict=True):
        h = box[0].stop - box[0].start
        w = box[1].stop - box[1].start
        if (GLYPH_MIN_PX <= h <= GLYPH_MAX_PX and w <= GLYPH_MAX_ASPECT * h
                and GLYPH_MIN_FILL <= area / (h * w) <= GLYPH_MAX_FILL):
            glyphs.append((box[0].stop, box[1].start, box[1].stop, h))
    if not glyphs:
        return None
    glyphs.sort()
    lines: list[list[tuple[int, int, int, int]]] = []
    for g in glyphs:
        for line in lines:
            last = line[-1]
            if abs(g[0] - last[0]) <= 1 and 0 <= g[1] - max(x[2] for x in line) <= max(g[3], last[3]):
                line.append(g)
                break
        else:
            lines.append([g])
    return line_ems([[x[3] for x in line] for line in lines if len(line) >= GLYPHS_PER_LINE])


def line_ems(lines: list[list[int]]) -> float | None:
    """The smallest em (px) of text lines given as their glyphs' heights on one baseline, or None if none.

    In a line holding both lowercase letters and capitals, digits or ascenders, the tallest glyph is the cap height
    and the shortest the x-height; those mixed lines tell which heights in this image are cap heights and which
    x-heights. Glyphs under PUNCTUATION_SHARE of a line's tallest (a colon's dot, a comma, a hyphen) are left out:
    they are neither, and one of them made a line of x-height letters read as mixed, its letters as a cap height,
    and every lowercase-only word of that size as capitals (8 Dec 2026: 11 pt figure text measured as 8.2 pt).
    """
    spans = []
    for h in lines:
        letters = [x for x in h if x >= PUNCTUATION_SHARE * max(h)]
        if len(letters) >= GLYPHS_PER_LINE:
            spans.append(letters)
    mixed = [h for h in spans if max(h) >= MIXED_LINE_RATIO * min(h)]
    caps = {max(h) for h in mixed}
    x_heights = {min(h) for h in mixed}
    ems = [max(h) / CAP_HEIGHT_PER_EM for h in mixed]
    for h in spans:
        if max(h) - min(h) > 1:
            continue  # tallest only a little above the rest, an ascender like 't': no reliable reference height
        size = max(h)
        near = lambda refs, size=size: any(abs(size - r) <= 1 for r in refs)  # noqa: E731
        # A line of one height is lowercase (x-height) when that height is an x-height elsewhere and never a cap
        # height; otherwise capitals or digits, as tick labels are.
        is_lowercase = near(x_heights) and not near(caps)
        ems.append(size / (X_HEIGHT_PER_EM if is_lowercase else CAP_HEIGHT_PER_EM))
    return min(ems) if ems else None


def displayed_pt(image_path: str, page_width_px: int = DEFAULT_PAGE_WIDTH_PX) -> tuple[float | None, int]:
    """(smallest text size in points as shown on a page `page_width_px` CSS px wide, image width in px)."""
    from PIL import Image  # smallest_text_px has already proved pillow importable

    em = smallest_text_px(image_path)
    width = Image.open(image_path).size[0]
    if em is None:
        return None, width
    return em * min(1.0, page_width_px / width) * PT_PER_CSS_PX, width


def small_figure_text(path: str, text: str, page_width_px: int = DEFAULT_PAGE_WIDTH_PX,
                      min_pt: float = DEFAULT_MIN_TEXT_PT) -> list[Finding]:
    """Embedded figures whose smallest text line would show below `min_pt` points on the page."""
    found = []
    seen: set[str] = set()
    for n, embed, target, resolved in links(path, text):
        if not embed or resolved is None or not resolved.lower().endswith(FIGURE_EXTENSIONS) or resolved in seen:
            continue
        seen.add(resolved)
        pt, width = displayed_pt(resolved, page_width_px)
        if pt is not None and pt < min_pt:
            found.append(Finding(Kind.SMALL_FIGURE_TEXT, n,
                                 "'%s': smallest text about %.1f pt at %d px page width (image %d px wide); "
                                 "draw it narrower or with larger fonts" % (target, pt, page_width_px, width)))
    return found


# Facts of GitHub's maths syntax: display maths between $$ marks (on their own lines or not), inline maths between single $
# marks on one line; a $ after a backslash is a literal dollar. Asked of GitHub on 2026-12-20: a formula has no space just
# inside its marks and no digit after them, so "$5 and $10" and "$5-$10" are prices.
DISPLAY_MATH_RE = re.compile(r"\$\$(.+?)\$\$", re.DOTALL)
INLINE_MATH_RE = re.compile(r"(?<![\\$])\$(?![\s$])([^$\n]+?)(?<![\s\\])\$(?![\d$])")
CODE_SPAN_RE = re.compile(r"(`[^`]*`)")
# Facts of GitHub's page, read on 2026-12-20 from the script that draws its formulas (chunk-lazy-element-math-renderer):
# a formula whose source holds one of these shows as a red error box with its source; so does one with more than 1,000
# opening braces, and every formula after the page's 2,000th. GitHub's Markdown API still reports all of them as maths.
GITHUB_REFUSED_MACROS = ("DeclareMathOperator", "DeclarePairedDelimiters", "renewtagform", "newtagform", "colorbox", "fcolorbox", "hphantom",
                         "vphantom", "phantom", "operatorname", "Newextarrow", "definecolor", "mathchoice", "unicode", "mmlToken")
GITHUB_MAX_BRACES = 1000
GITHUB_MAX_BRACES_PAGE = 2000
# Fact: CommonMark lets a backslash escape any ASCII punctuation, and GitHub applies that inside $...$ and $$...$$ too
# (rendered 2026-12-07: \, \{ \} \; \\ \| \! \: all lost their backslash), so such a TeX command changes silently.
ESCAPED_IN_MATH_RE = re.compile(r"\\[!-/:-@\[-`{-~]")
# Facts of LaTeX: the spacing commands and words that join two relations in one display, and the relation signs.
DISPLAY_JOINER_RE = re.compile(r"\\q?quad\b|\\text\{\s*(?:and|or|where)\s*\}")
RELATION_RE = re.compile(r"(?<![<>!=\\])=(?!=)|\\(?:le|leq|ge|geq|approx|neq|equiv)\b|(?<!\\)[<>]")
# Facts of LaTeX: commands whose argument is words, the fonts and accents that make a letter another symbol, the Greek letters.
_WORDS = re.compile(r"\\(?:text\w*|mathrm|mathop|operatorname|begin|end)\s*\{(?:[^{}]|\{[^{}]*\})*\}")
_SUBSCRIPT = re.compile(r"_\s*(?:\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}|\\[A-Za-z]+|[^\s{])")
_TRANSPOSE = re.compile(r"\^\s*(?:\{\s*)?(?:T\b|\\top\b)(?:\s*\})?")
_MARKED = r"\\(?:hat|widehat|bar|overline|tilde|widetilde|vec|dot|check|mathbb|mathcal|mathbf|mathfrak|mathscr|boldsymbol)"
_GREEK = (r"\\(?:(?:var)?(?:epsilon|theta|rho|sigma|phi|pi|kappa)|alpha|beta|gamma|delta|zeta|eta|iota|lambda|mu|nu|xi|tau|upsilon|chi|psi|omega"
          r"|Gamma|Delta|Theta|Lambda|Xi|Pi|Sigma|Upsilon|Phi|Psi|Omega|ell)(?![A-Za-z])")
_SYMBOL = re.compile(rf"(?:({_MARKED})\s*(?:\{{\s*)?)?({_GREEK}|(?<![\\A-Za-z])[A-Za-z])|\\[A-Za-z]+")
KNOWN_SYMBOLS = {r"\pi"}  # a constant every reader knows; Euler's number is written \exp, since a bare e reads as a variable
_SECTION = re.compile(r"^##\s+(.*)$", re.MULTILINE)
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t]*#*$", re.MULTILINE)
_TABLE_RULE = re.compile(r"^[ \t>]*\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")  # the line under a table's heads
_HTML_TABLE = re.compile(r"<table\b", re.IGNORECASE)
_CALCULATED_CELL = re.compile(r"\d[^=]*(?:\s(?:[\u00d7\u00b7/+\u2212*-]|\\times|\\cdot)\s|[\u00b2)]\s*)[^=]*(?:=|\u2248|\\approx)[^=]*\d")  # "0.599 \u00d7 15.66 = 9.39", "exp(2.05) = 7.78": numbers put in, and what comes out
_LINK_TARGET = re.compile(r"\]\([^)\s]*\)")
_NO_RESULTS = re.compile(r"\bno results yet\b", re.IGNORECASE)
_CLAUSE = re.compile(r"(?:where|what|why|how|when|who|which|whether)\b", re.IGNORECASE)  # the first word of a heading that is a clause ("Where the formula comes from")
_QUOTED = re.compile(r"\"[^\"]*\"|\u201c[^\u201d]*\u201d")
_POWER = re.compile(r"\^\s*(?:\{[^{}]*\}|\\[A-Za-z]+|[^\s{])")
_ARGUMENT = re.compile(r"\((?:[^()]|\([^()]*\))*\)|\\[lcdv]?dots(?![A-Za-z])")  # of a function: p_k(x) names p; and the dots of a list
_RANGE = re.compile(r"\\[lcdv]?dots(?![A-Za-z])|\.\.")  # classes k = 1, ..., K name both ends
_FIRST_PERSON = re.compile(r"\b(?:[Ww]e|[Oo]urs?|[Oo]urselves)\b")
_SYMBOL_TABLE = re.compile(r"^[ \t>]*\|\s*\**(?:symbols?|notation)\**\s*\|.*\n[ \t>]*\|[ \t>:|-]+\n((?:[ \t>]*\|.*(?:\n|$))*)", re.MULTILINE | re.IGNORECASE)
_GLOBAL_SECTION = re.compile(r"notation|symbols", re.IGNORECASE)


def blank(match: re.Match[str]) -> str:
    """The match as spaces, its line breaks kept, so that every offset after it stays."""
    return re.sub(r"[^\n]", " ", match.group(0))


def masked_code(text: str) -> str:
    """`text` with fenced code and code spans blanked, offsets kept."""
    lines, fenced = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            lines.append(" " * len(line))
        else:
            lines.append(" " * len(line) if fenced else CODE_SPAN_RE.sub(blank, line))
    return "\n".join(lines)


@dataclass(frozen=True)
class Formula:
    """One formula: its source without the $ marks, where that starts and ends in the text, and whether it has its own line."""

    tex: str
    start: int
    end: int
    display: bool


def formulas(text: str) -> list[Formula]:
    """Every formula outside code, in reading order."""
    masked = masked_code(text)
    found = [Formula(m.group(1), m.start(1), m.end(1), True) for m in DISPLAY_MATH_RE.finditer(masked)]
    found += [Formula(m.group(1), m.start(1), m.end(1), False) for m in INLINE_MATH_RE.finditer(DISPLAY_MATH_RE.sub(blank, masked))]
    return sorted(found, key=lambda f: f.start)


def _line(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def undrawable_maths(text: str) -> list[Finding]:
    """Formulas that GitHub's page shows as an error or changes silently: refused commands, too many braces, eaten backslashes."""
    found, braces = [], 0
    for f in formulas(text):
        line = _line(text, f.start)
        refused = [m for m in GITHUB_REFUSED_MACROS if "\\" + m in f.tex]
        if refused:
            found.append(Finding(Kind.UNDRAWN_MATHS, line, "GitHub refuses \\%s and shows the source in a red box; write \\mathrm{...} for an operator's name" % ", \\".join(refused)))
        eaten = sorted({m.group(0) for m in ESCAPED_IN_MATH_RE.finditer(f.tex)})
        if eaten:
            found.append(Finding(Kind.UNDRAWN_MATHS, line, "GitHub drops the backslash of %s; write a space as a plain space, \\lbrace \\rbrace for braces, "
                                 "\\Vert for a norm, and each line of a multi-line display as its own $$ block" % " ".join(eaten)))
        braces += f.tex.count("{")
        if f.tex.count("{") > GITHUB_MAX_BRACES:
            found.append(Finding(Kind.UNDRAWN_MATHS, line, "over %d opening braces in one formula; split it" % GITHUB_MAX_BRACES))
    if braces > GITHUB_MAX_BRACES_PAGE:
        found.append(Finding(Kind.UNDRAWN_MATHS, 0, "%d opening braces in the note's formulas; GitHub draws none after the first %d, so split the note" % (braces, GITHUB_MAX_BRACES_PAGE)))
    return found


def symbols(tex: str) -> list[str]:
    """The symbols of a formula, each with its accent or font and without its subscript: `\\hat f_k(x)` gives `\\hat f` and `x`."""
    plain = _TRANSPOSE.sub(" ", _SUBSCRIPT.sub(" ", _WORDS.sub(" ", tex)))
    if r"\int" in plain:
        plain = re.sub(r"(?<![A-Za-z])d(?=\s*[A-Za-z\\])", " ", plain)
    return [" ".join(filter(None, m.groups())) for m in _SYMBOL.finditer(plain) if m.group(2)]


def _size(tex: str) -> int:
    """How many symbols a reader sees in a formula: letters, digits and signs, a command counted as one."""
    words = re.sub(r"\\(?:text\w*|mathrm|mathop|left|right|[bB]igg?[lr]?)(?![A-Za-z])", "", re.sub(_MARKED + r"(?![A-Za-z])", "", tex))
    return len(re.sub(r"[{}\s_^]", "", re.sub(r"\\[A-Za-z]+", "X", words)))


def _defined(text: str) -> set[str]:
    """The symbols that the symbol tables of a text define: all of a first cell, and a lone one named in a meaning ("row $i$")."""
    known: set[str] = set()
    for table in _SYMBOL_TABLE.finditer(text):
        for row in table.group(1).splitlines():
            cells = re.split(r"(?<!\\)\|", row.strip(" \t>").strip("|"))
            for f in formulas(cells[0]):
                known.update(symbols(f.tex))
            for f in formulas("|".join(cells[1:])):
                lone = symbols(f.tex)
                known.update(lone if len(lone) == 1 and _size(f.tex) == 1 else [])
    return known


def _told(section: str) -> set[str]:
    """The symbols that stand by themselves among the words of a section: "the noise variance $\\sigma^2$", "the chance $p_k(x)$ of class $k$", "$n > 0$ rows", "classes $k = 1..K$".

    A formula names the symbol it begins with, when no other stands beside it. That words stand there is seen, not whether they explain: a reader judges that.
    """
    known: set[str] = set()
    for line in DISPLAY_MATH_RE.sub(blank, masked_code(section)).split("\n"):
        if line.lstrip(" \t>").startswith(("|", "#")):
            continue
        for tex in INLINE_MATH_RE.findall(line):
            head = RELATION_RE.split(re.sub(r"\\(?:in|sim)(?![A-Za-z])", "=", tex))[0]
            named = set(symbols(_POWER.sub("", _ARGUMENT.sub("", head))))
            known.update(named if len(named) == 1 else ())
            if _RANGE.search(tex):
                known.update(symbols(tex)[-1:])
    return known


def unreadable_maths(text: str, max_inline: int = DEFAULT_MAX_INLINE, shared: str = "") -> list[Finding]:
    """Formulas a reader cannot follow: a symbol no table defines, a long formula inside a sentence, two equations in one display.

    A symbol is defined in words where it stands (`_told`), for its section and every later one; or by a table headed "Symbol", which a posted note
    may still have: one in a section whose heading names notation or symbols, or above the first section, holds for the whole note; any other holds
    for its own section. `shared`: another note whose symbols hold here too (the overview of a set).
    """
    found = []
    for f in formulas(text):
        line = _line(text, f.start)
        if f.display and sum(bool(RELATION_RE.search(piece)) for piece in DISPLAY_JOINER_RE.split(f.tex)) > 1:
            found.append(Finding(Kind.JOINED_EQUATIONS, line, "%r; give each its own $$ block (a condition such as k = 1..K goes in the text)" % " ".join(f.tex.split())[:70]))
        if not f.display and _size(f.tex) > max_inline:
            found.append(Finding(Kind.LONG_INLINE, line, "%r has %d symbols (at most %d in a sentence); put it on its own $$ lines" % (f.tex[:60], _size(f.tex), max_inline)))
    sections = _sections(text)
    everywhere = (KNOWN_SYMBOLS | _defined(shared) | _told(shared)).union(*(_defined(body) for _, body in sections if not (head := _SECTION.match(body)) or _GLOBAL_SECTION.search(head.group(1))))
    told: set[str] = set()
    for start, body in sections:
        missing: dict[str, int] = {}
        told |= _told(body)
        known = everywhere | told | _defined(body)
        for f in formulas(body):
            for symbol in symbols(f.tex):
                if symbol not in known:
                    missing.setdefault(symbol, _line(text, start + f.start))
        found += [Finding(Kind.UNDEFINED_SYMBOL, line, "$%s$ is not explained before it is used; say in words what it is where it first stands (the noise variance $s^2$)" % symbol)
                  for symbol, line in missing.items()]
    return found


# Sections that stay tables or text, by the headings the results-note skill gives them.
_NO_PICTURE_NEEDED = re.compile(r"(?:question|answer|summary|what do we compare|the closest paper|how we searched|literature search|conclusion|limits|limitations|all numbers|appendix|references"
                                r"|internal sources)\b", re.IGNORECASE)
_NUMBERING = re.compile(r"^(?:\d+(?:\.\d+)*[.):]?|[A-Z]\d*[.)])\s+")  # of a heading: it changes when a section is put in before it
_PICTURE = re.compile(r"!\[(?:[^\[\]]|\[[^\]]*\])*\][(\[]|!\[\[|<(?:img|svg)\b", re.IGNORECASE)
_NUMBER_CELL = re.compile(r"[*_~$\s\u2248<>\u2212+(\[-]*(?:\d[\d,]*(?:\.\d+|\.?\d*[eE][+-]?\d+)|\d[\d,]*\s*(?:%|points?\b|\u00b1|\(|to\b|and\b|,|/|of\b|[*_$\s]*$))")
_HTML_CELL = re.compile(r"<td\b[^>]*>([^<]*)", re.IGNORECASE)
_DECIMAL = re.compile(r"(?<![\w.])\d+\.\d+")


def _sections(text: str) -> list[tuple[int, str]]:
    """(offset, text) of the part above the first `## ` heading and of each section."""
    cuts = [0, *(m.start() for m in _SECTION.finditer(masked_code(text))), len(text)]
    return [(start, text[start:end]) for start, end in itertools.pairwise(cuts) if end > start]


def heading(section: str) -> str:
    """The heading of a section without its number."""
    head = _SECTION.match(section)
    return _NUMBERING.sub("", head.group(1).strip()) if head else ""


def unpictured_results(path: str, text: str, posted: str = "", table_numbers: int = DEFAULT_TABLE_NUMBERS,
                       prose_numbers: int = DEFAULT_PROSE_NUMBERS) -> list[Finding]:
    """The sections that give results in numbers with no picture before them, each by its heading.

    `path`: the note's file; a local picture counts only when its file is there. `posted`: the version its readers have, where a section under
    the same heading may stand without a picture (a wrong number in an old note is corrected without waiting for a figure). The summary
    above the first heading is held to its tables only. A note that says `no results yet` there has none: its numbers are those of a worked example.
    """
    if _NO_RESULTS.search(_sections(text)[0][1] if text else ""):
        return []
    missing = {line for line, embed, _, found in links(path, text) if embed and found is None}
    allowed = {_NUMBERING.sub("", f.detail) for f in unpictured_results(path, posted)} if posted else set()
    found = []
    for start, body in _sections(text):
        head = _SECTION.match(body)
        if _NO_PICTURE_NEEDED.match(heading(body)):
            continue
        first, tables, prose = _line(text, start), 0, 0
        calculated = {n for table in _markdown_tables(body) if _is_calculation(table[1]) for n in range(table[0] + first - 1, table[0] + first + len(table[1]) + 1)}
        for n, line in enumerate(DISPLAY_MATH_RE.sub(blank, masked_code(body)).split("\n"), first):
            if _PICTURE.search(line) and n not in missing:
                break
            row = line.lstrip(" \t>")  # a table may stand in a list or a quote
            if n in calculated:
                continue
            if row.startswith("|"):
                tables += sum(bool(_NUMBER_CELL.match(cell)) for cell in re.split(r"(?<!\\)\|", row.strip().strip("|"))[1:])
            elif cells := _HTML_CELL.findall(line):
                tables += sum(bool(_NUMBER_CELL.match(cell)) for cell in cells)
            else:
                prose += len(_DECIMAL.findall(line)) if head else 0
        name = head.group(1).strip() if head else "above the first heading"
        if (tables >= table_numbers or prose >= prose_numbers) and _NUMBERING.sub("", name) not in allowed:
            found.append(Finding(Kind.UNPICTURED_RESULT, first, name))
    return found


def _markdown_tables(text: str) -> list[tuple[int, list[str]]]:
    """Each Markdown table outside code: the line of its heads, and its rows below the rule."""
    lines = masked_code(text).split("\n")
    ruled = [n for n, line in enumerate(lines, 1) if n > 1 and "|" in line and _TABLE_RULE.match(line) and "|" in lines[n - 2]]
    return [(n - 1, list(itertools.takewhile(lambda line: "|" in line, lines[n:]))) for n in ruled]


def _is_calculation(rows: list[str]) -> bool:
    """Whether a table is a step of a calculation: at least a third of its rows have a cell with the numbers put in and what comes out."""
    done = [any(_CALCULATED_CELL.search(cell) for cell in re.split(r"(?<!\\)\|", _LINK_TARGET.sub("]", row))) for row in rows]
    return bool(done) and 3 * sum(done) >= len(done)


def _tables(text: str) -> list[int]:
    """The line of each table outside code that holds results: Markdown's by the rule under its heads, HTML's by its tag. A step of a calculation is none:
    its reader wants it (29 December 2026: "This form is much better", of a calculation told in one small table a step)."""
    html = [n for n, line in enumerate(masked_code(text).split("\n"), 1) if _HTML_TABLE.search(line)]
    return sorted([n for n, rows in _markdown_tables(text) if not _is_calculation(rows)] + html)


def _question_headings(text: str) -> dict[str, int]:
    """Each heading that asks (a question mark outside quotation marks) or is a clause, without its number, and its line; the title of the note is none."""
    named = [(_NUMBERING.sub("", m.group(2)), m) for m in _HEADING.finditer(masked_code(text)) if len(m.group(1)) > 1]
    return {name: _line(text, m.start()) for name, m in named if "?" in _QUOTED.sub("", name) or _CLAUSE.match(name)}


def unread_form(text: str, posted: str = "", max_tables: int = DEFAULT_MAX_TABLES) -> list[Finding]:
    """What the readers of a note turned away from: a heading that is a question or a clause, more than `max_tables` tables, a table of symbols.

    `posted`: the version its readers have. A question that is a heading there, as many tables as it has, and its tables of symbols may stand.
    """
    kept = _question_headings(posted)
    found = [Finding(Kind.QUESTION_HEADING, line, "%r is a question or a clause: name what the section holds (\"Ranking of the models\", \"Derivation of the steepness formula\")" % name)
             for name, line in _question_headings(text).items() if name not in kept]
    lines, allowed = _tables(text), max(max_tables, len(_tables(posted)))
    if len(lines) > allowed:
        found.append(Finding(Kind.TOO_MANY_TABLES, lines[allowed], "%d tables of results, at most %d (a calculation with its numbers put in is not counted): show each result as one figure and one sentence, and put the full numbers into "
                             "data/<result>.csv beside the note" % (len(lines), allowed)))
    symbol_tables = [_line(text, m.start()) for m in _SYMBOL_TABLE.finditer(masked_code(text))]
    if len(symbol_tables) > len(_SYMBOL_TABLE.findall(masked_code(posted))):
        found.append(Finding(Kind.SYMBOL_TABLE, symbol_tables[0], "say in words what a symbol is where it first stands, in place of the table"))
    return found


def first_person(text: str, posted: str = "") -> list[Finding]:
    """The lines in which a note says "we" or "our" of its writers.

    Code, formulas, links' addresses and quoted words are left out. `posted`: a note whose readers already have it in that voice may stay so.
    """
    def spoken(note: str) -> list[int]:
        plain = re.sub(r"\]\([^)\n]*\)", blank, _QUOTED.sub(blank, re.sub(r"\$[^$\n]+\$", blank, masked_code(note))))
        return [_line(note, m.start()) for m in _FIRST_PERSON.finditer(plain)]
    if spoken(posted):
        return []
    return [Finding(Kind.FIRST_PERSON, line, "\"we\" or \"our\": call each method by its name and make the method, the test or the data the subject")
            for line in dict.fromkeys(spoken(text))]


def check_note(path: str, *, figures: bool = True, maths: bool = False, page_width_px: int = DEFAULT_PAGE_WIDTH_PX,
               min_pt: float = DEFAULT_MIN_TEXT_PT) -> list[Finding]:
    """The checks on one note. `maths`: hold it to explained symbols, a picture for each result and the form that is read too, as a posted note is; a working note may define a symbol in
    words (2026-12-20: ten notes of another project do). Raises FigureCheckUnavailable when `figures` and the libraries are missing."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    found = hard_wraps(text) + math_fences(text) + dead_links(path, text)
    if maths:
        found += undrawable_maths(text) + unreadable_maths(text) + unpictured_results(path, text) + unread_form(text) + first_person(text)
    if figures:
        found += small_figure_text(path, text, page_width_px, min_pt)
    return found


def summarise(findings: list[Finding]) -> str:
    """Count per kind, then up to MAX_REPORTED lines of each."""
    out = []
    for kind in Kind:
        mine = [f for f in findings if f.kind == kind]
        if not mine:
            continue
        out.append("  %s: %d" % (kind, len(mine)))
        out += ["    line %d: %s" % (f.line, f.detail) for f in mine[:MAX_REPORTED]]
        if len(mine) > MAX_REPORTED:
            out.append("    ... and %d more" % (len(mine) - MAX_REPORTED))
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("notes", nargs="+")
    ap.add_argument("--page-width", type=int, default=DEFAULT_PAGE_WIDTH_PX, help="page width in CSS px")
    ap.add_argument("--min-pt", type=float, default=DEFAULT_MIN_TEXT_PT, help="smallest acceptable figure text")
    ap.add_argument("--maths", action="store_true", help="as a posted note: also its symbols, the formulas GitHub draws, a picture before the numbers of each result, its headings and its tables")
    ap.add_argument("--no-figures", action="store_true", help="skip the figure text check")
    ap.add_argument("--unwrap", action="store_true", help="write each note with its hard wraps joined (one line per paragraph) in place of checking")
    args = ap.parse_args(argv)
    if args.unwrap:
        for note in args.notes:
            with open(note) as f:
                text = f.read()
            fixed = unwrap(text)
            if " ".join(fixed.split()) != " ".join(text.split()):
                raise RuntimeError("%s: unwrapping changed more than line breaks; fix unwrap() before using it on this file" % note)
            with open(note, "w") as f:
                f.write(fixed)
            print("%s: %d -> %d lines" % (note, text.count("\n"), fixed.count("\n")))
        return 0
    status = 0
    for note in args.notes:
        try:
            findings = check_note(note, figures=not args.no_figures, maths=args.maths, page_width_px=args.page_width,
                                  min_pt=args.min_pt)
            unchecked = ""
        except FigureCheckUnavailable as exc:
            findings = check_note(note, figures=False, maths=args.maths)
            unchecked = " (FIGURES NOT CHECKED: %s)" % exc
            status = max(status, 2)
        link = obsidian_link(note)
        print("%s: %s%s%s" % (note, "FAIL" if findings else "INCOMPLETE" if unchecked else "ok", unchecked, "\n  open: " + link if link else ""))
        if findings:
            print(summarise(findings))
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
