#!/usr/bin/env python3
"""Check a request ledger: every ask the reader made, and every decision inherited from an accepted page, is answered in the notes.

The ledger is a Markdown table (``references/note_sets.md``) with columns ``#``, ``ask`` and ``answered in``. Each
``answered in`` cell holds one or more targets separated by ``;``:

- ``NOTE.md``: the note exists among the notes;
- ``NOTE.md#Heading words``: the note has a heading containing those words (case ignored);
- ``NOTE.md fig FILE.png``: the note shows that figure (an image link to it).

A row with an empty cell, or with a target the notes do not hold, is a gap. A cell reading ``pending`` marks an ask
whose note is not drafted yet (one item first): it is listed, and it is a gap unless ``--allow-pending`` is given,
which is right while the set is being drafted and never for the final send. Exit 1 with the gaps listed; 0 when
every row is answered.

Usage::

    ledger_check.py LEDGER.md NOTES_DIR [--allow-pending]
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

# Facts of the ledger format (references/note_sets.md) and of Markdown.
ROW_RE = re.compile(r"^\|\s*(\d+)\s*\|(.*)\|(.*)\|\s*$")
TARGET_RE = re.compile(r"^(?P<note>[\w./-]+\.md)(?:#(?P<heading>[^;]+?))?(?:\s+fig\s+(?P<figure>[\w./-]+\.png))?$")
HEADING_RE = re.compile(r"^#{1,6}\s+(.*)$", re.MULTILINE)
PENDING = "pending"  # the cell of an ask whose note is not drafted yet
IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)")


@dataclass(frozen=True)
class Row:
    """One ledger row: its number, the ask in the reader's words and the cell naming where it is answered."""

    number: int
    ask: str
    answered_in: str


def read_ledger(text: str) -> list[Row]:
    """The ledger's rows, in order; header and separator lines are skipped."""
    rows = []
    for line in text.splitlines():
        match = ROW_RE.match(line)
        if match:
            rows.append(Row(int(match.group(1)), match.group(2).strip(), match.group(3).strip()))
    return rows


def _plain(heading: str) -> str:
    return re.sub(r"[*_`]", "", heading).lower()


def pending(rows: list[Row]) -> list[int]:
    """The numbers of the rows marked ``pending``."""
    return [row.number for row in rows if row.answered_in.strip().lower() == PENDING]


def gaps(rows: list[Row], notes_dir: Path, *, allow_pending: bool = False) -> list[str]:
    """One line per row the notes do not answer, naming the row and what is missing; ``pending`` rows count unless allowed."""
    found = []
    for row in rows:
        if row.answered_in.strip().lower() == PENDING:
            if not allow_pending:
                found.append(f"row {row.number}: pending; draft its note before the final send ({row.ask[:60]!r})")
            continue
        targets = [t.strip() for t in row.answered_in.split(";") if t.strip()]
        if not targets:
            found.append(f"row {row.number}: nothing answers it ({row.ask[:70]!r})")
        for target in targets:
            match = TARGET_RE.match(target)
            if match is None:
                found.append(f"row {row.number}: {target!r} is not NOTE.md, NOTE.md#Heading or NOTE.md fig FILE.png")
                continue
            note = notes_dir / match["note"]
            if not note.is_file():
                found.append(f"row {row.number}: {match['note']} is not among the notes")
                continue
            text = note.read_text()
            if match["heading"] and not any(_plain(match["heading"]).strip() in _plain(h) for h in HEADING_RE.findall(text)):
                found.append(f"row {row.number}: {match['note']} has no heading with {match['heading'].strip()!r}")
            if match["figure"] and not any(Path(src).name == Path(match["figure"]).name for src in IMAGE_RE.findall(text)):
                found.append(f"row {row.number}: {match['note']} does not show {match['figure']}")
    return found


def main(argv: list[str] | None = None) -> int:
    """Print the gaps (exit 1) or that every row is answered (exit 0)."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("ledger", type=Path)
    parser.add_argument("notes_dir", type=Path)
    parser.add_argument("--allow-pending", action="store_true", help="while drafting one item first: rows marked pending are listed, not gaps")
    args = parser.parse_args(argv)
    rows = read_ledger(args.ledger.read_text())
    if not rows:
        print(f"[ledger_check] {args.ledger}: no rows; write the reader's asks as | # | ask | answered in |")
        return 1
    found = gaps(rows, args.notes_dir, allow_pending=args.allow_pending)
    waiting = pending(rows)
    if waiting and args.allow_pending:
        print(f"[ledger_check] {len(waiting)} rows pending (not drafted yet): {', '.join(map(str, waiting))}")
    if found:
        print(f"[ledger_check] {len(found)} gaps in {len(rows)} rows:\n  " + "\n  ".join(found))
        return 1
    print(f"[ledger_check] all {len(rows)} rows answered in {args.notes_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
