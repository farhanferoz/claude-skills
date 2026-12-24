"""The words and numbers of a text: numbers matched against a stored result, and one text held against its rewrite."""

from __future__ import annotations

import re
import sys
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "research-report" / "scripts"))
import verify_numbers  # the number checker of the research-report skill, in the same plugin

NUMBER = re.compile(r"(?<![\w.])([-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?)(?!\w|\.\d)\s*(%)?", re.IGNORECASE)
YEARS = range(1900, 2101)  # a whole number in this range is read as a year, as in verify_numbers
CITATION = re.compile(r"\\cite[a-z]*\*?(?:\[[^\]]*\])*\{([^}]*)\}|(?<![\w.])@([\w:.-]*\w)|\b(CITE)\b", re.IGNORECASE)
CROSS_REFERENCE = re.compile(
    r"\\(?:eq|c|C|auto|page)?ref\{([^}]*)\}|\b((?:Figure|Fig\.|Table|Section|Appendix|Equation|Eq\.)\s*~?\s*[A-Z]?\d*(?:\.\d+)*)|\b(REF)\b"
)
MATH = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]", re.DOTALL)
POWER_OF_TEN = re.compile(r"(?<=\d)\s*(?:\\times|×)\s*10\s*\^\s*\{?\s*([-+]?\d+)\s*\}?")
SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
SUPERSCRIPT_POWER = re.compile(r"(?<=\d)\s*×\s*10([⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)")


def flat(text: str) -> str:
    """The text as a reader sees it, on one line: LaTeX and Markdown marks gone, numbers in one form."""
    if "\\" in text:  # LaTeX comments; Markdown with formulas comes here too, so a per cent sign after a number stays
        text = re.sub(r"(?<![\\\d])(?<!\d )%.*", "", text)
    text = SUPERSCRIPT_POWER.sub(lambda m: f"e{m[1].translate(SUPERSCRIPTS)}", text.replace("−", "-"))
    text = POWER_OF_TEN.sub(r"e\1", text)
    text = re.sub(r"(?<=\d)(?:\{,\}|,|\\,)(?=\d{3}(?!\d))", "", text)
    text = re.sub(r"\\(?:emph|textbf|textit|text|mathrm)\{([^{}]*)\}", r"\1", text)
    text = text.replace("\\%", "%").replace("~", " ").replace("\\,", " ")
    return " ".join(re.sub(r"[$*`]", "", text).split())


@dataclass(frozen=True)
class Number:
    """A number of a text: as written, its value, whether a per cent sign follows, and where it ends."""

    token: str
    value: float
    percent: bool
    start: int
    end: int


def without_addresses(text: str) -> str:
    """The text without what only looks like a number of it: link targets, formulas, headings' and lists' own numbers."""
    text = re.sub(r"\]\([^)\s]*\)(?:\{[^}]*\})?|https?://\S+|\\(?:label|ref|cite[a-z]*|includegraphics)(?:\[[^\]]*\])?\{[^}]*\}", "] ", text)
    text = re.sub(r"(?m)^(?:#+ +\d+(?:\.\d+)*\.?|\*\*\d+(?:\.\d+)*\.?|\d+\.) ", "", text)
    return MATH.sub(lambda m: m[0] if not re.search(r"[A-Za-z]", re.sub(r"\\times|\\%", "", m[0])) else " ", text)


def numbers(flat_text: str) -> list[Number]:
    """Every number that claims something, digits or words; years and the numbers of figures and sections are left out."""
    found = []
    for m in NUMBER.finditer(flat_text):
        value = float(m[1])
        is_year = m[1].isdigit() and int(m[1]) in YEARS and not m[2]
        if not is_year and not verify_numbers.SKIP_CONTEXT.search(flat_text[: m.start()].rstrip()):
            found.append(Number(m[1], value, bool(m[2]), m.start(), m.end()))
    for m in verify_numbers.WORD_NUM.finditer(flat_text):
        if m[1].lower() != "one":  # mostly a pronoun
            found.append(Number(m[1].lower(), float(verify_numbers.WORDS[m[1].lower()]), False, m.start(), m.end()))
    return sorted(found, key=lambda n: n.start)


def shown_by(number: Number, row: str) -> bool:
    """Is the number in the row: as it stands, rounded, without its sign, as a power of ten, in per cent, or as a round figure?"""
    row = flat(row)
    stored = {float(m[1]) for m in NUMBER.finditer(row)}
    stored |= {-v for v in stored}  # "lower by 0.3" stands for a stored -0.3
    if number.percent:
        stored |= {v * 100 for v in stored}
    mantissa, _, exponent = number.token.lower().partition("e")
    if exponent and not number.token.isalpha():
        return _rounds_to(float(mantissa), mantissa, {v / 10 ** int(exponent) for v in stored})
    if verify_numbers.traces(number.value, number.token, stored, row):
        return True
    return not number.token.isalpha() and _rounds_to(number.value, mantissa, stored)


def _rounds_to(value: float, token: str, stored: Iterable[float]) -> bool:
    """Within half of the last place that is written; an exact half may go either way. "1000" is written to its 1."""
    zeros = len(token) - len(token.rstrip("0")) if token.lstrip("+-").isdigit() else 0
    half = 0.5 * 10.0 ** (zeros - len(token.partition(".")[2]))
    return any(abs(v - value) <= half * (1 + 1e-9) for v in stored)  # the last factor: 6.05 is not exact in binary


@dataclass(frozen=True)
class Comparison:
    """What a rewrite changed: what is refused, and what a reader should look at."""

    refused: list[str]
    listed: list[str]


def compare(old: str, new: str, word_lists: dict, past: Iterable[tuple[str, str]], copied_run: int) -> Comparison:
    """Hold a rewrite against its original. `past` is (name, text) of the author's papers, against copied runs of words."""
    refused = []
    for what, read in {
        "number or unit": lambda t: _numbers_with_units(t, word_lists["units"]),
        "symbol": _symbols,
        "citation": _citations,
        "cross-reference": _cross_references,
    }.items():
        refused += _difference(what, read(old), read(new))
    refused += [f"copied from {name}: “{run}”" for name, run in copied_runs(old, new, past, copied_run)]
    listed = []
    for kind, words in word_lists["listed"].items():
        listed += _difference(kind, _count_words(old, words), _count_words(new, words))
    return Comparison(refused, listed)


def _difference(what: str, old: Counter[str], new: Counter[str]) -> list[str]:
    gone, added = old - new, new - old
    return [f"{what} gone: {item} (x{n})" for item, n in sorted(gone.items())] + [
        f"{what} added: {item} (x{n})" for item, n in sorted(added.items())
    ]


def _numbers_with_units(text: str, units: list[str]) -> Counter[str]:
    text = flat(text)
    found: Counter[str] = Counter()
    for n in numbers(text):
        following = re.match(r"\s*([^\s.,;:)]+)", text[n.end :])
        unit = "%" if n.percent else following[1] if following and following[1] in units else ""
        found[f"{n.value:g} {unit}".strip()] += 1
    return found


def _symbols(text: str) -> Counter[str]:
    contents = ("".join((next(g for g in m.groups() if g)).split()) for m in MATH.finditer(text))
    return Counter(c for c in contents if re.search(r"[A-Za-z]", re.sub(r"\\times|\\%", "", c)))


def _citations(text: str) -> Counter[str]:
    return Counter(k.strip() for m in CITATION.finditer(text) for k in next(g for g in m.groups() if g is not None).split(","))


def _cross_references(text: str) -> Counter[str]:
    found = (" ".join(next(g for g in m.groups() if g is not None).replace("~", " ").split()) for m in CROSS_REFERENCE.finditer(text))
    return Counter(f for f in found if f == "REF" or ":" in f or re.search(r"\d|\b[A-Z]$|_", f))


def _count_words(text: str, words: list[str]) -> Counter[str]:
    text = flat(text).lower()
    return Counter({w: n for w in words if (n := len(re.findall(rf"\b{re.escape(w)}\b", text)))})


def copied_runs(old: str, new: str, past: Iterable[tuple[str, str]], length: int) -> list[tuple[str, str]]:
    """Runs of at least `length` words of the new text that stand in a past paper and not in the old text."""
    words = _words(new)
    known = _runs(_words(old), length)
    found = []
    for name, text in past:
        theirs = _runs(_words(text), length)
        hits = [i for i in range(len(words) - length + 1) if (r := tuple(words[i : i + length])) in theirs and r not in known]
        start = previous = None
        for i in [*hits, None]:
            if start is not None and (i is None or i != previous + 1):
                found.append((name, " ".join(words[start : previous + length])))
                start = None
            start, previous = (i if start is None else start), i
    return found


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", flat(text).lower())


def _runs(words: list[str], length: int) -> set[tuple[str, ...]]:
    return {tuple(words[i : i + length]) for i in range(len(words) - length + 1)}
