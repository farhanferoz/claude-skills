#!/usr/bin/env python3
"""Checks a Markdown note must pass before an owner reads it in Obsidian.

Why (owner, 2026-11-29, after about an hour lost on notes that looked broken in Obsidian: "How can you ensure that
this won't ever happen again?"): Obsidian shows every single newline as a line break, so a hard-wrapped paragraph
reads as a ragged column; it shows a ```math fence as grey code, not as an equation; a relative link to a moved file
opens nothing; and a figure drawn wide with small fonts is scaled down until its labels cannot be read. Each check
here finds one of those, with the line it is on.

Used by three callers, so the rule exists once:
  * note_format_guard.sh (PreToolUse, Write|Edit): hard wraps and math fences in the text being written;
  * note_handover_guard.sh (Stop): every check on each vault note a reply names, plus the Obsidian link rule;
  * this file as a command: `python3 note_check.py NOTE.md [...]` before handing a note over (exit 1 on a finding).

The figure check needs numpy, scipy and pillow. Without them it raises FigureCheckUnavailable, which the callers
report as "figures not checked", never as a pass.
"""
from __future__ import annotations

import argparse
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


def check_note(path: str, *, figures: bool = True, page_width_px: int = DEFAULT_PAGE_WIDTH_PX,
               min_pt: float = DEFAULT_MIN_TEXT_PT) -> list[Finding]:
    """Every check on one note. Raises FigureCheckUnavailable when `figures` and the libraries are missing."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    found = hard_wraps(text) + math_fences(text) + dead_links(path, text)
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
            findings = check_note(note, figures=not args.no_figures, page_width_px=args.page_width,
                                  min_pt=args.min_pt)
            unchecked = ""
        except FigureCheckUnavailable as exc:
            findings = check_note(note, figures=False)
            unchecked = " (FIGURES NOT CHECKED: %s)" % exc
            status = max(status, 2)
        link = obsidian_link(note)
        print("%s: %s%s%s" % (note, "FAIL" if findings else "ok", unchecked, "\n  open: " + link if link else ""))
        if findings:
            print(summarise(findings))
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
