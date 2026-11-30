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
"""

from __future__ import annotations

import html
import json
import re
import subprocess
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

#: Inline and display maths as the explainer builders write them: \( \), \[ \], $ $, $$ $$ (a format fact).
_MATHS = re.compile(r"\\\(.*?\\\)|\\\[.*?\\\]|\$\$.*?\$\$|\$[^$]*\$", re.S)
_TAG = re.compile(r"<[^>]+>")
#: Block-level tags that end one unit of extra text (a paragraph, table cell or list item: a format fact).
_BLOCK = re.compile(r"</?(?:p|td|th|li|tr|div|dt|dd|br)\b[^>]*>", re.I)
_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’.,%/-]*")
#: The shared measure, at its place in the skills repository (a layout fact).
DENSITY_LUA = Path(__file__).resolve().parents[4] / "research-report/skills/research-plan/assets/density.lua"


def prose_words(text: str) -> int:
    """Words of prose in `text`: maths and HTML tags removed, entities decoded."""
    return len(_WORD.findall(html.unescape(_TAG.sub(" ", _MATHS.sub(" ", text)))))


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
