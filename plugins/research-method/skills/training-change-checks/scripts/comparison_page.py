#!/usr/bin/env python3
"""comparison_page.py   one page for one comparison of versions: the table, its yardsticks, and what is missing.

    comparison_page.py check SHEET.yaml     every fault of the sheet at once, nothing written
    comparison_page.py plan SHEET.yaml      the same before the scores exist: all but the numbers is checked, and the measures are fixed
    comparison_page.py page SHEET.yaml      the page beside the sheet (SHEET.page.md); refused while a fault is left
    comparison_page.py judge SHEET.yaml [--swap] [--objection TEXT]   a separate reader rules on the page without the versions' names

The sheet names the question, what each answer changes, the prediction, the versions with their runs, the reference
(simulator, true system) and the measures, each tied to a question that a user of the result would ask. The program reads
the numbers from the score files, puts the reference in the first row, sets every gap beside how far two trainings of one
version differ and beside the way from a simple forecast to the best possible one, and says no "better": the ruling is the
separate reader's (verdict_question.md). A table made from OLD results goes the same way as a new run's.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

import yaml

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE / "comparison_questions.yaml"
VERDICT = HERE / "verdict_question.md"
STAMP = "<!-- comparison_page.py -->"  # the first line of every page, by which a guard knows it
DIGITS = 3  # of a printed number, never as a power of ten
WIDE = 8  # more measures than this are printed one a row, the versions side by side
STAND_INS = ("Ash", "Birch", "Cedar", "Elm", "Hazel", "Juniper", "Larch", "Maple", "Oak", "Pine", "Rowan", "Willow")  # for the versions' names
SCORES_NOTHING = {"best", "worse", "better", "times", "x"}  # words of a unit that measures one version by another


class Kind(StrEnum):
    """What sort of number a measure is; each has its own way of being misread."""

    SIZE = "size"  # in the quantity's own unit, or in % of its normal variation
    RATIO = "ratio"  # needs `of`: the measure on this page that gives the size of what it is divided by
    CORRELATION = "correlation"
    NATS = "nats"
    TIME = "time"


class When(StrEnum):
    TRAINED = "trained"  # what the versions were trained to do
    ROLLOUT = "rollout"  # the model fed with its own output, or any use beyond the training
    COST = "cost"


@dataclass(frozen=True)
class Version:
    name: str
    runs: tuple[str, ...]
    repeats: tuple[str, ...]  # further trainings, read only for how far two trainings of one version differ


@dataclass(frozen=True)
class Measure:
    name: str
    asks: str
    says: str
    kind: Kind
    unit: str
    when: When
    good: str
    of: str | None
    source: dict[str, Any]


@dataclass(frozen=True)
class Row:
    """One measure's numbers: a value for each run, the reference, the simple forecast, two trainings of one version."""

    measure: Measure
    values: dict[str, list[float]]
    reference: float | None
    simple: float | None
    repeat: float | None


class SheetError(Exception):
    """The sheet makes no comparison; the message holds every fault."""


Table = list[dict[str, str]]


def _need(where: str, given: dict[str, Any], names: dict[str, str]) -> list[str]:
    return [f"{where}: `{name}` is missing: {what}" for name, what in names.items() if given.get(name) in (None, "", {}, [])]


def _versions(sheet: dict[str, Any], faults: list[str]) -> list[Version]:
    found = [Version(name, tuple(map(str, v.get("runs") or [])), tuple(map(str, v.get("repeats") or []))) for name, v in (sheet.get("versions") or {}).items()]
    if not 1 < len(found) <= len(STAND_INS):
        faults.append(f"versions: a comparison has 2 to {len(STAND_INS)}")
    if len({len(v.runs) for v in found}) > 1:
        faults.append("versions: unequal numbers of trainings (" + ", ".join(f"{v.name}: {len(v.runs)}" for v in found)
                      + "); compare as many of each, and name the others under `repeats`: they only show how far two trainings of one version differ")
    if not any(len(v.runs) + len(v.repeats) > 1 for v in found) and not sheet.get("repeat_unknown"):
        faults.append("versions: nothing shows how far two trainings of one version differ; name a second one under `repeats`, or say in `repeat_unknown` why there is none")
    return found


def _spelled_out(measures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A measure with `each: {lead: [1, 4]}` once for each value, `{lead}` filled in; its `simple` may give a number for each."""
    out: list[dict[str, Any]] = []
    for m in measures:
        (word, values), *more = (m.get("each") or {None: [None]}).items()
        if more:
            raise SheetError(f"- measure {m.get('name')!r}: `each` runs over one word")
        for value in values:
            filled = json.loads(json.dumps(m).replace(f"{{{word}}}", str(value)))
            simple = (filled.get("source") or {}).get("simple")
            if isinstance(simple, dict):
                filled["source"]["simple"] = simple[str(value)]
            out.append(filled)
    return out


def _measures(sheet: dict[str, Any], versions: list[Version], asked: dict[str, str], faults: list[str]) -> list[Measure]:
    found: list[Measure] = []
    others = {v.name.lower() for v in versions} | SCORES_NOTHING
    for m in _spelled_out(sheet.get("measures") or []):
        where = f"measure {m.get('name', '(no name)')!r}"
        missing = _need(where, m, {
            "name": "a name a reader knows", "asks": f"one of {', '.join(asked)}", "says": "what the number is, in one sentence", "kind": f"one of {', '.join(Kind)}",
            "unit": "its unit", "when": f"one of {', '.join(When)}", "good": "low, high, reference, or the number it should have", "source": "where its numbers are read"})
        faults += missing
        if missing:
            continue
        try:
            one = Measure(str(m["name"]), str(m["asks"]), str(m["says"]), Kind(m["kind"]), str(m["unit"]), When(m["when"]), str(m["good"]), m.get("of"), m["source"])
        except ValueError as wrong:
            faults.append(f"{where}: {wrong}")
            continue
        if one.asks not in asked:
            faults.append(f"{where}: answers none of the questions ({', '.join(asked)}); that it separates the versions is no reason to show it")
        if any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", one.unit, re.IGNORECASE) for word in others):
            faults.append(f"{where}: the unit `{one.unit}` measures one version by another; give the quantity itself, in its unit or in % of its normal variation")
        found.append(one)
    sized = {m.name for m in found if m.kind is Kind.SIZE}
    faults += [f"measure {m.name!r}: a ratio hides whether the thing is large or tiny; `of` must name the measure on this page that gives the size of what it is divided by"
               for m in found if m.kind is Kind.RATIO and m.of not in sized]
    return found


@dataclass(frozen=True)
class Scores:
    """The score files, each read once; paths are taken from the sheet's folder."""

    base: Path
    tables: dict[Path, Table]

    def path(self, given: str, run: str) -> Path:
        path = Path(given.replace("{run}", run)).expanduser()
        return path if path.is_absolute() else self.base / path

    def number(self, source: dict[str, Any], run: str) -> float:
        """One number of one run. A `typed` one must stand in the file it is said to come from."""
        times = float(source.get("times", 1))
        if "typed" in source:
            value, path = source["typed"][run], self.path(str(source["from"]), run)
            if str(value) not in path.read_text(encoding="utf-8"):
                raise SheetError(f"{value} does not stand in {path}")
            return float(value) * times
        path = self.path(str(source["file"]), run)
        if path not in self.tables:
            with path.open(encoding="utf-8") as handle:
                self.tables[path] = list(csv.DictReader(handle))
        want = {k: str(v).replace("{run}", run) for k, v in (source.get("row") or {}).items()}
        rows = [r for r in self.tables[path] if all(r.get(k) == v for k, v in want.items())]
        if len(rows) != 1:
            raise SheetError(f"{len(rows)} rows of {path} fit {want}, one is needed")
        value = float(rows[0][source["column"]])
        return (value**0.5 if source.get("root") else value) * times

    def unused(self, sheet: dict[str, Any], measures: list[Measure]) -> list[str]:
        """Columns of numbers that no measure reads and `left_out` does not name."""
        used = {str(m.source.get("column")) for m in measures} | {k for m in measures for k in (m.source.get("row") or {})}
        left = [re.compile(re.escape(str(k)).replace(r"\*", ".*")) for k in sheet.get("left_out") or {}]
        seen = dict.fromkeys(name for table in self.tables.values() for row in table[:50] for name, value in row.items() if name and _is_number(value))
        return [name for name in seen if name not in used and not any(p.fullmatch(name) for p in left)]


def _is_number(text: str | None) -> bool:
    try:
        float(text or "")
    except ValueError:
        return False
    return True


def _row(measure: Measure, versions: list[Version], reference: str | None, scores: Scores) -> Row:
    source = measure.source
    values = {v.name: [scores.number(source, run) for run in v.runs] for v in versions}
    known = source.get("typed")
    again = [values[v.name] + [scores.number(source, run) for run in v.repeats if known is None or run in known] for v in versions]
    apart = [max(v) - min(v) for v in again if len(v) > 1]
    simple = source.get("simple")
    return Row(measure, values, scores.number(source, reference) if reference and source.get("reference", True) else None,
               scores.number(source, simple) if isinstance(simple, str) else simple, max(apart) if apart else None)


def _fixed(sheet: Path) -> Path:
    return sheet.with_suffix(".measures.json")


def _mark(measures: list[Measure]) -> str:
    return hashlib.sha256(json.dumps([[m.name, m.asks, m.kind, m.when, m.good] for m in measures]).encode()).hexdigest()


def read_sheet(path: Path, *, numbers: bool = True) -> tuple[dict[str, Any], list[Version], list[Row]]:
    """The whole comparison, or every fault of it at once; without `numbers`, the score files are not opened."""
    sheet = yaml.safe_load(path.read_text(encoding="utf-8"))
    faults = _need("sheet", sheet, {"question": "the one question the comparison answers", "predicted": "what was expected and why, written before the scores were read, or that nobody predicted it"})
    if len({str(v) for v in (sheet.get("answers") or {}).values()}) <= 1:
        faults.append("sheet: `answers` names what is done after each answer, and two of them differ; else the comparison changes nothing")
    asked = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8")).get(sheet.get("kind")) or {}
    if not asked:
        faults.append(f"sheet: `kind` must be one of those in {QUESTIONS}, which holds the questions that a user of such a result asks")
    versions = _versions(sheet, faults)
    measures = _measures(sheet, versions, asked, faults)
    answered, skipped = {m.asks for m in measures}, sheet.get("not_asked") or {}
    faults += [f"question `{q}` ({text}) has no measure; add one, or say in `not_asked` why it cannot be asked" for q, text in asked.items() if q not in answered and not skipped.get(q)]
    if not any(m.when is When.TRAINED for m in measures) and not sheet.get("no_trained"):
        faults.append("measures: none is about what the versions were trained to do; add it, or say in `no_trained` why not")
    reference = (sheet.get("reference") or {}).get("run")
    if not reference and not sheet.get("no_reference"):
        faults.append("sheet: no `reference` (simulator, true system, best possible), so nobody can say what to expect; name its run, or say in `no_reference` why there is none")
    scores, rows = Scores(path.parent, {}), []
    for m in measures if numbers else []:
        try:
            rows.append(_row(m, versions, reference, scores))
        except (SheetError, KeyError, OSError, ValueError) as wrong:
            faults.append(f"measure {m.name!r}: no number for every version ({type(wrong).__name__}: {wrong}); no cell stays empty")
    faults += [f"score files: the column `{name}` is not on the page; add its measure, or name it in `left_out` with the reason" for name in scores.unused(sheet, measures)]
    if _fixed(path).exists() and json.loads(_fixed(path).read_text())["mark"] != _mark(measures) and not sheet.get("changed"):
        faults.append("measures: not those of the first page; say in `changed` what was changed after the numbers were seen, and why")
    if faults:
        raise SheetError("\n".join(f"- {f}" for f in faults))
    return sheet, versions, rows


def _said(value: float | None) -> str:
    if value is None:
        return "-"
    size = f"{value:.{DIGITS}g}"
    return size if "e" not in size else f"{value:.0f}" if abs(value) > 1 else f"{value:.{DIGITS - 1 - math.floor(math.log10(abs(value)))}f}"


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _cell(values: list[float]) -> str:
    return _said(values[0]) if len(values) == 1 else f"{_said(_mean(values))} ({_said(min(values))} to {_said(max(values))})"


def _table(head: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(line) + " |" for line in [head, ["---"] * len(head), *rows]]


def _numbers(title: str, part: list[Row], versions: list[Version], reference: str | None) -> list[str]:
    """One block of the scores: the versions as rows with the reference first, or, for many measures, a measure a row."""
    names = [f"**{reference}**"] * bool(reference) + [v.name for v in versions]
    cells = {r.measure.name: [_said(r.reference)] * bool(reference) + [_cell(r.values[v.name]) for v in versions] for r in part}
    if len(part) > WIDE:
        return [f"## {title}", "", *_table(["Measure", *names], [[name, *own] for name, own in cells.items()]), ""]
    return [f"## {title}", "", *_table(["", *cells], [[name, *(own[i] for own in cells.values())] for i, name in enumerate(names)]), ""]


def _explained(rows: list[Row], asked: dict[str, str], reference: str) -> list[list[str]]:
    """A line for each kind of number: the question it answers, what it is, its unit, what is good, and the measures of that kind."""
    kinds: dict[tuple[str, ...], list[str]] = {}
    for m in (r.measure for r in rows):
        kinds.setdefault((asked[m.asks], m.says, m.unit, f"near the {reference}'s" if m.good == "reference" else m.good), []).append(m.name)
    return [[*kind, "; ".join(names)] for kind, names in kinds.items()]


def render(sheet: dict[str, Any], versions: list[Version], rows: list[Row], fixed: dict[str, Any]) -> str:
    """The page: what is asked, what to expect, the numbers with the reference first, and the yardsticks."""
    asked = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))[sheet["kind"]]
    reference = sheet.get("reference") or {}
    expected = f"**{reference['name']}** (first): {reference['what']}. Its numbers are what to expect." if reference else f"**No reference:** {sheet['no_reference']}"
    out = [STAMP, f"# {sheet['question']}", "", "**What each answer changes.** " + " ".join(f"{k}: {v}." for k, v in sheet["answers"].items()), "", f"**Predicted.** {sheet['predicted']}", "", expected, "",
           "## What is measured", "", *_table(["Question", "What the number is", "Unit", "Good is", "Measures"], _explained(rows, asked, reference.get("name", "reference"))), ""]
    for q, why in (sheet.get("not_asked") or {}).items():
        out += [f"Not asked: {asked[q]} {why}", ""]
    for when, title in ((When.TRAINED, "What the versions were trained to do"), (When.ROLLOUT, "Beyond the training (forecasts fed back)"), (When.COST, "Cost")):
        part = [r for r in rows if r.measure.when is when]
        out += _numbers(title, part, versions, reference.get("name")) if part else []
    gaps = [[_mean(v) for v in r.values.values()] for r in rows]
    out += ["## How large is a gap", "", "A version can stand anywhere between the simple forecast and the best possible one.", "",
            *_table(["Measure", "Largest gap between the versions", "Two trainings of one version differ by up to", "Simple forecast", "Best possible"],
                    [[r.measure.name, _said(max(g) - min(g)), _said(r.repeat), _said(r.simple), _said(r.reference)] for r, g in zip(rows, gaps, strict=True)]), ""]
    for name, title in (("simple", "Simple forecast"), ("repeat_unknown", "How far two trainings of one version differ"), ("conditions", "Conditions"), ("changed", "Measures changed after the first page")):
        out += [f"**{title}.** {sheet[name]}", ""] if sheet.get(name) else []
    out += [f"**Left out.** {name}: {why}." for name, why in (sheet.get("left_out") or {}).items()]
    return "\n".join([*out, "", f"Measures fixed {fixed['at']}, {fixed['when']}.", ""])


def fix_measures(path: Path, measures: list[Measure], when: str) -> dict[str, Any]:
    """The measures as they were first written down; a later change has to be explained on the page."""
    if not _fixed(path).exists():
        _fixed(path).write_text(json.dumps({"at": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "when": when, "mark": _mark(measures)}))
    return json.loads(_fixed(path).read_text())


def plan(path: Path) -> None:
    sheet, versions, _ = read_sheet(path, numbers=False)
    asked = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))[sheet["kind"]]
    measures = _measures(sheet, versions, asked, [])
    scores = Scores(path.parent, {})
    there = [m.name for m in measures if "file" in m.source and any(scores.path(str(m.source["file"]), run).exists() for v in versions for run in v.runs)]
    fix_measures(path, measures, "when some scores already existed" if there else "before the scores existed")


def write_page(path: Path) -> Path:
    sheet, versions, rows = read_sheet(path)
    fixed = fix_measures(path, [r.measure for r in rows], "when the scores already existed")
    page = path.with_suffix(".page.md")
    page.write_text(render(sheet, versions, rows, fixed), encoding="utf-8")
    return page


TEXT = {"type": "string"}


def _object(properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


SCHEMA = _object({
    "could_the_test_have_shown_a_difference": TEXT,
    "measures": {"type": "array", "items": _object({"measure": TEXT, "gap_in_physical_words": TEXT, "would_a_user_notice": {"enum": ["yes", "no", "cannot tell"]}, "why": TEXT})},
    "groups": {"type": "array", "items": _object({"versions": {"type": "array", "items": TEXT}, "what_sets_them_apart": TEXT})},
    "ruling": TEXT, "answer_that_follows": TEXT, "against_the_prediction": TEXT, "what_would_reopen_it": TEXT, "faults_of_the_page": {"type": "array", "items": TEXT}})


def hidden_names(versions: list[Version], *, swap: bool) -> dict[str, str]:
    """A word that says nothing for each name (one word, so that "Ash and Birch" can be put back); `swap` counts from the other end."""
    return {v.name: word for v, word in zip(reversed(versions) if swap else versions, STAND_INS, strict=False)}


def _put(text: str, names: dict[str, str]) -> str:
    """`names` replaced in one pass, the longest first, so that no replacement is replaced again."""
    found = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return re.sub(rf"(?<!\w)(?:{found})(?!\w)", lambda m: names[m.group(0)], text)


@dataclass(frozen=True)
class Reader:
    model: str
    effort: str
    dollars: str

    def ask(self, text: str) -> tuple[dict[str, Any], dict[str, Any]]:
        """A separate session that has only `text`: no tools, no folder, no rule files, no memory."""
        command = ["claude", "-p", "--safe-mode", "--restricted", "--strict-mcp-config", "--no-session-persistence", "--tools", "", "--model", self.model, "--effort", self.effort,
                   "--max-budget-usd", self.dollars, "--output-format", "json", "--json-schema", json.dumps(SCHEMA)]
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CCAGE", "CLAUDE_CODE", "CLAUDECODE"))}
        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="comparison-judge-") as empty:
            done = subprocess.run(command, input=text, cwd=empty, env=env, capture_output=True, text=True, check=False)
        try:
            said = json.loads(done.stdout)
            return said["structured_output"], {"seconds": round(time.monotonic() - started), "dollars": said.get("total_cost_usd")}
        except (json.JSONDecodeError, KeyError) as wrong:
            raise SheetError(f"no ruling ({type(wrong).__name__}, exit {done.returncode}): {done.stdout[-400:]} {done.stderr[-400:]}") from wrong


def judge(path: Path, reader: Reader, *, swap: bool, objection: str | None) -> dict[str, Any]:
    """The ruling on the page as it is now, with the versions' names put back."""
    page = write_page(path)
    names = hidden_names(read_sheet(path)[1], swap=swap)
    text = f"{VERDICT.read_text(encoding='utf-8')}\n\n{page.read_text(encoding='utf-8').removeprefix(STAMP)}"
    if objection:
        before = json.loads(path.with_suffix(".ruling.json").read_text(encoding="utf-8"))["answer"]
        text += f"\n\n## The ruling that was given on this page\n\n{json.dumps(before, indent=1)}\n\n## An objection to it\n\n{objection}\n"
    answer, cost = reader.ask(_put(text, names))
    back = json.loads(_put(json.dumps(answer, ensure_ascii=False), {new: old for old, new in names.items()}))
    return {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "page": hashlib.sha256(page.read_bytes()).hexdigest(), "swap": swap, "objection": objection, **cost, "answer": back}


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", choices=("check", "plan", "page", "judge"))
    parser.add_argument("sheet", type=Path)
    parser.add_argument("--swap", action="store_true", help="count the versions from the other end")
    parser.add_argument("--objection", help="an objection to the ruling beside the sheet; it changes only on a new number")
    parser.add_argument("--out", type=Path, help="where the ruling goes (default: SHEET.ruling.json)")
    parser.add_argument("--model", default="claude-opus-5-6")
    parser.add_argument("--effort", default="high")
    parser.add_argument("--dollars", default="3")
    a = parser.parse_args()
    try:
        if a.command == "check":
            read_sheet(a.sheet)
            print("no fault")
        elif a.command == "plan":
            plan(a.sheet)
            print("no fault; the measures are fixed")
        elif a.command == "page":
            print(write_page(a.sheet))
        else:
            ruling = judge(a.sheet, Reader(a.model, a.effort, a.dollars), swap=a.swap, objection=a.objection)
            out = a.out or a.sheet.with_suffix(".ruling.json")
            out.write_text(json.dumps(ruling, indent=1, ensure_ascii=False), encoding="utf-8")
            print(f"{out}\n{ruling['answer']['ruling']}")
    except SheetError as wrong:
        print(f"{a.sheet}: refused\n{wrong}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
