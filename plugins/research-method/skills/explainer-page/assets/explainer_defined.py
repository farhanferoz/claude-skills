"""Definition check for an explainer page: nothing in an equation or a figure that the page does not define.

On the two-stage page (2 Dec 2026) five versions in a row each held something undefined (a symbol, a kind of mark, a
curve), each found by the owner. The builder hands over each section's equations (TeX lines per block), its figures'
trace names and axis titles, and the section's marks: the printed list of what each drawn thing is.

A symbol is defined when it stands left of `=` or `\\sim` in its block; folded word lists do not count, except for a
distribution's name after `\\sim`. A symbol that is defined must be used again, except the block's first (its target).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence

_LETTER = "[A-Za-z\u03b1-\u03c9\u0391-\u03a9][\u0302\u0304]?"  # a letter, with its hat or bar
_TOKEN = re.compile(_LETTER)
_SUB = r"(?:_(?:\{[^{}]*\}|\w))?"
#: A symbol with its subscript, power and argument, then `=` or `~`: the place it is defined.
_DEFINED = re.compile(rf"({_LETTER}){_SUB}(?:\^(?:\{{[^{{}}]*\}}|\w))?(?:\([^()]*\))?\s*[=~]")
_DISTRIBUTION = re.compile(rf"~\s*({_LETTER})")
#: A lone letter in an axis title: part of no word (a format fact: titles are plain text with Unicode subscripts).
_LONE = re.compile(rf"(?<![A-Za-z])({_LETTER})(?![A-Za-z])")


class DefinedError(ValueError):
    """Something on the page is not defined, or is defined and never used."""


def _plain(tex: str) -> str:
    """TeX with its words and commands removed, so that what is left are symbols, `=` and `~`."""
    tex = re.sub(r"\\(?:text|mathrm)\{[^{}]*\}", " ", tex)
    tex = re.sub(r"\\bar\{(\w)\}", "\\1\u0304", re.sub(r"\\hat\{(\w)\}", "\\1\u0302", tex)).replace(r"\sim", "~")
    return re.sub(r"\\[A-Za-z]+|\\.|&", " ", tex)


def symbol_problems(block: Sequence[str], words: Iterable[str]) -> list[str]:
    """Symbols of one equation block that are undefined there, or defined and used nowhere else in it."""
    plain = [re.sub(r"\s+(?=[=~])", "", _plain(line)) for line in block]
    text = "\n".join(plain)
    defined = [m[1] for m in _DEFINED.finditer(text)]
    known = set(defined) | ({m[1] for m in _DISTRIBUTION.finditer(text)} & set(_LONE.findall(" ".join(words))))
    tokens = _TOKEN.findall(text)
    out = [f"symbol {s} is used but not defined in its equations" for s in dict.fromkeys(tokens) if s not in known]
    return out + [f"symbol {s} is defined but never used" for s in dict.fromkeys(defined[1:]) if tokens.count(s) == defined.count(s)]


def check_defined(
    title: str,
    blocks: Sequence[Sequence[str]],
    words: Sequence[str],
    names: Sequence[str | None],
    axes: Sequence[str],
    marks: Mapping[str, str],
) -> None:
    """Refuse a section with an undefined or unused symbol, or a drawn thing (trace name, axis letter) that is not explained."""
    out = [f"equations {k}: {p}" for k, b in enumerate(blocks, 1) for p in symbol_problems(b, words)]
    drawn = set(names)
    out += ["a curve or mark has no name"] if None in drawn or "" in drawn else []
    out += [f"'{n}' is drawn but not in the section's marks" for n in sorted(n for n in drawn if n and n not in marks)]
    out += [f"'{n}' is in the section's marks but not drawn" for n in marks if n not in drawn]
    defined = {m[1] for b in blocks for line in b for m in _DEFINED.finditer(re.sub(r"\s+(?=[=~])", "", _plain(line)))}
    out += [f"axis '{a}': {s} is not defined in the equations" for a in dict.fromkeys(axes) for s in dict.fromkeys(_LONE.findall(a)) if s not in defined]
    if out:
        raise DefinedError(f"{title}:\n  " + "\n  ".join(out) + "\nRemedy: define it in the equations or the marks, or remove it.")
