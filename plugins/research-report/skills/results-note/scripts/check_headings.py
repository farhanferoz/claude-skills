#!/usr/bin/env python3
"""Have a note's headings judged by readers who see only its title and headings, and keep what they said.

    check_headings.py check NOTE.md                         two readers; exit 1 naming each heading that both object to
    check_headings.py keep NOTE.md "HEADING" --because "…"  a stopped heading stays, with its reason on record
    check_headings.py refusal NOTE.md                       what still stands in the way, from the records alone (a guard asks this)

A heading that was cleared or kept once stays so while the note keeps its title: only new wordings are judged. The readers
do not see the text, so a clear heading over the wrong section passes. Records: ~/.cache/claude/heading_checks.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

QUESTION = Path(__file__).resolve().parent.parent / "references" / "headings_question.md"
RECORDS = Path(os.environ.get("HEADING_CHECKS_DIR", Path.home() / ".cache" / "claude" / "heading_checks"))
STANDING = {"question", "answer", "references", "internal sources"}  # sections every note of the skill has under these names
CLEAR = "clear"
VERDICTS = [CLEAR, "sentence", "label", "riddle", "thin"]
SCHEMA = {
    "type": "object",
    "required": ["headings"],
    "properties": {
        "headings": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["heading", "about", "verdict", "missing"],
                "properties": {"heading": {"type": "string"}, "about": {"type": "string"}, "verdict": {"enum": VERDICTS}, "missing": {"type": "string"}},
            },
        }
    },
}


def outline(note: Path) -> tuple[str, list[str], list[str]]:
    """The title, every heading line as it stands, and the headings to be judged (level 2 to 4, without the standing ones)."""
    text = re.sub(r"^```.*?^```", "", note.read_text(encoding="utf-8"), flags=re.DOTALL | re.MULTILINE)
    text = re.split(r"^## Internal sources[ \t]*$", text, maxsplit=1, flags=re.MULTILINE)[0]  # never published
    lines = [line.strip() for line in text.splitlines() if re.match(r"#{1,4} ", line)]
    titles = [line[2:].strip() for line in lines if line.startswith("# ")]
    judged = [name for line in lines if not line.startswith("# ") and (name := line.lstrip("#").strip()).lower() not in STANDING]
    return (titles[0] if titles else note.stem), lines, judged


def record_path(note: Path, title: str) -> Path:
    """The record of one note: its place on disk and its title."""
    return RECORDS / (hashlib.sha256(f"{note.resolve()}\n{title}".encode()).hexdigest() + ".json")


def load(note: Path, title: str) -> dict[str, dict[str, str]]:
    """What is on record, by heading."""
    path = record_path(note, title)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def store(note: Path, title: str, record: dict[str, dict[str, str]]) -> None:
    """Writes the record."""
    RECORDS.mkdir(parents=True, exist_ok=True)
    record_path(note, title).write_text(json.dumps(record, indent=1, ensure_ascii=False), encoding="utf-8")


def ask(lines: list[str], args: argparse.Namespace) -> list[dict[str, str]]:
    """One reader's verdict on each heading; it runs in an empty folder and sees nothing but the list."""
    prompt = QUESTION.read_text(encoding="utf-8") + "\n\n## The title and the headings\n\n" + "\n".join(lines)
    env = {key: value for key, value in os.environ.items() if not key.startswith(("CCAGE", "CLAUDE_CODE", "CLAUDECODE"))}
    command = [args.claude, "-p", "--safe-mode", "--restricted", "--strict-mcp-config", "--no-session-persistence", "--tools", "", "--model", args.model]
    command += ["--effort", args.effort, "--max-budget-usd", str(args.dollars), "--output-format", "json", "--json-schema", json.dumps(SCHEMA)]
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(command, input=prompt, cwd=empty, env=env, capture_output=True, text=True, timeout=args.seconds, check=False)
    if done.returncode != 0:
        msg = f"the reader did not answer: {(done.stderr or done.stdout)[-400:]}"
        raise RuntimeError(msg)
    return json.loads(done.stdout)["structured_output"]["headings"]


def check(note: Path, args: argparse.Namespace) -> None:
    """Two readers on the headings that are not settled yet."""
    title, lines, judged = outline(note)
    record = load(note, title)
    if all(record.get(name, {}).get("state") in ("clear", "kept") for name in judged):
        return
    with concurrent.futures.ThreadPoolExecutor(args.readers) as pool:
        answers = list(pool.map(lambda _: ask(lines, args), range(args.readers)))
    said = [{one["heading"].lstrip("#").strip(): one for one in answer} for answer in answers]
    for name in judged:
        if record.get(name, {}).get("state") in ("clear", "kept"):
            continue
        found = [answer.get(name) for answer in said]
        if None in found:
            msg = f"a reader left out the heading {name!r}: run the check again."
            raise RuntimeError(msg)
        objects = all(one["verdict"] != CLEAR for one in found)
        record[name] = {"state": "stopped" if objects else "clear", "verdict": " / ".join(one["verdict"] for one in found), "missing": found[0]["missing"]}
    store(note, title, record)


def unsettled(note: Path) -> dict[str, str]:
    """Each heading that no reader has judged or that is stopped without a reason, with the line that says so."""
    title, _, judged = outline(note)
    record = load(note, title)
    lines = {}
    for name in judged:
        state = record.get(name, {}).get("state")
        if state is None:
            lines[name] = f'heading not judged yet: "{name}"'
        elif state == "stopped":
            lines[name] = f'heading stopped ({record[name]["verdict"]}): "{name}", missing: {record[name]["missing"]}'
    return lines


def refusal(note: Path) -> list[str]:
    """The lines of `unsettled`."""
    return list(unsettled(note).values())


def main() -> int:
    """The three commands."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["check", "keep", "refusal"])
    parser.add_argument("note", type=Path)
    parser.add_argument("heading", nargs="?")
    parser.add_argument("--because")
    parser.add_argument("--readers", type=int, default=2)
    parser.add_argument("--model", default="claude-sonnet-5-6")
    parser.add_argument("--effort", default="medium")
    parser.add_argument("--dollars", type=float, default=1.0, help="the most one reader may cost")
    parser.add_argument("--seconds", type=int, default=300)
    parser.add_argument("--claude", default="claude")
    args = parser.parse_args()
    if args.command == "check":
        check(args.note, args)
    if args.command == "keep":
        title, _, judged = outline(args.note)
        if args.heading not in judged or not (args.because or "").strip():
            parser.error("keep needs a heading of the note, word for word, and --because with the reason")
        store(args.note, title, load(args.note, title) | {args.heading: {"state": "kept", "because": args.because}})
    left = refusal(args.note)
    print("\n".join(left) if left else "every heading is clear or kept with a reason")
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
