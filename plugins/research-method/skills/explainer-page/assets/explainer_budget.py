"""Word budgets for an explainer page: refuse a section whose prose is over budget, slot by slot and in total.

An explainer page is built by a script from sections with fixed slots (lead, symbols, captions, takeaway, extra text).
A cap on one slot alone moves the text into the others (30 Nov 2026: a 60-word cap on one lead grew that section's
symbol list from 53 to 171 words and added two captions of 58 and 76), so every slot has a cap AND the section has a
total. Maths is not counted: a formula is not prose the reader wades through.

Use from a builder:

    from explainer_budget import Budget, Section, check_page, word_table
    sections = [Section(title, lead, symbols, captions, takeaway, extra) for row in rows]
    print(word_table(sections))
    check_page(sections)            # raises BudgetError naming every section and slot over budget
"""

from __future__ import annotations

import html
import re
from collections.abc import Sequence
from dataclasses import dataclass, field

#: Inline and display maths in the forms explainer builders use: \( \), \[ \], $ $, $$ $$ (a file-format fact).
_MATHS = re.compile(r"\\\(.*?\\\)|\\\[.*?\\\]|\$\$.*?\$\$|\$[^$]*\$", re.S)
_TAG = re.compile(r"<[^>]+>")
_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’.,%/-]*")


def prose_words(text: str) -> int:
    """Words of prose in `text`: maths and HTML tags removed, entities decoded."""
    return len(_WORD.findall(html.unescape(_TAG.sub(" ", _MATHS.sub(" ", text)))))


@dataclass(frozen=True)
class Budget:
    """Word caps per slot and per section. Defaults: the owner's 'not too verbose' (27 Nov) made numeric (30 Nov)."""

    lead: int = 45  # two sentences: what the section shows and what to look at
    symbol: int = 18  # one symbol's meaning, one line
    symbols_total: int = 120  # the folded symbol list as a whole
    caption: int = 35  # two lines under a figure: what is drawn, what the slider moves and over what range
    takeaway: int = 35  # the one thing to keep
    extra: int = 120  # any other prose (a short table's text); a worked-number table counts here
    section_total: int = 250  # all prose in the section, so no slot can absorb another's cut


@dataclass(frozen=True)
class Section:
    """The prose slots of one section, as the builder renders them."""

    title: str
    lead: str
    symbols: Sequence[tuple[str, str]] = ()
    captions: Sequence[str] = ()
    takeaway: str = ""
    extra: str = ""
    budget: Budget = field(default_factory=Budget)

    def counts(self) -> dict[str, int]:
        sym = [prose_words(f"{a} {b}") for a, b in self.symbols]
        cap = [prose_words(c) for c in self.captions]
        parts = {
            "lead": prose_words(self.lead),
            "symbols": sum(sym),
            "captions": sum(cap),
            "takeaway": prose_words(self.takeaway),
            "extra": prose_words(self.extra),
        }
        return {**parts, "total": sum(parts.values()), "longest symbol": max(sym, default=0),
                "longest caption": max(cap, default=0)}

    def problems(self) -> list[str]:
        c, b = self.counts(), self.budget
        caps = {"lead": b.lead, "symbols": b.symbols_total, "takeaway": b.takeaway, "extra": b.extra,
                "total": b.section_total, "longest symbol": b.symbol, "longest caption": b.caption}
        return [f"{self.title}: {slot} has {c[slot]} words, cap {cap}" for slot, cap in caps.items() if c[slot] > cap]


class BudgetError(ValueError):
    """A section's prose is over budget."""


def check_page(sections: Sequence[Section]) -> None:
    """Refuse the page if any section is over budget in any slot or in total."""
    problems = [p for s in sections for p in s.problems()]
    if problems:
        msg = ("Over the word budget:\n  " + "\n  ".join(problems) + "\nRemedy: cut the words, put numbers in hover "
               "or the companion file, show the idea in a panel; moving text to another slot does not pass (the "
               "section total counts every slot).")
        raise BudgetError(msg)


def word_table(sections: Sequence[Section]) -> str:
    """The whole page's prose words, section by slot, printed at every build so a count is never read off one section."""
    cols = ("lead", "symbols", "captions", "takeaway", "extra", "total")
    rows = [f"{'section':<44}" + "".join(f"{c:>10}" for c in cols)]
    for s in sections:
        c = s.counts()
        rows.append(f"{s.title[:43]:<44}" + "".join(f"{c[k]:>10}" for k in cols))
    return "\n".join(rows)
