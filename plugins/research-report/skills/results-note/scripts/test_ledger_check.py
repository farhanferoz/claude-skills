"""Tests for ledger_check: a reader's ask with no answer in the notes is reported. No network.

Run: python3 -m pytest plugins/research-report/skills/results-note -q
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_check as lc

LEDGER = """| # | ask | answered in |
|---|---|---|
| 1 | "probability curves show why it works" (7 Dec 10:25) | c1.md fig curves.png |
| 2 | "what the regression heads should do" (6 Dec 15:58) | b1.md#What a head should learn |
| 3 | "error bars for free" (6 Dec 15:58) | b3.md |
| 4 | "keep the FFN as the only comparator" (demo, accepted) |  |
"""


def test_every_kind_of_gap_reported(tmp_path: Path) -> None:
    (tmp_path / "c1.md").write_text("# C1\n\n![Figure 1](../figures/other.png)\n")
    (tmp_path / "b1.md").write_text("# B1\n\n#### The heads\n")
    found = lc.gaps(lc.read_ledger(LEDGER), tmp_path)
    assert found == [
        "row 1: c1.md does not show curves.png",
        "row 2: b1.md has no heading with 'What a head should learn'",
        "row 3: b3.md is not among the notes",
        "row 4: nothing answers it ('\"keep the FFN as the only comparator\" (demo, accepted)')",
    ]


def test_answered_ledger_passes_and_exit_codes(tmp_path: Path) -> None:
    (tmp_path / "c1.md").write_text("# C1\n\n![Figure 1](../figures/curves.png)\n")
    (tmp_path / "b1.md").write_text("# B1\n\n#### What a **head** should learn\n")
    (tmp_path / "b3.md").write_text("# B3\n")
    ledger = tmp_path / "ledger.md"
    ledger.write_text(LEDGER.replace("(demo, accepted) |  |", "(demo, accepted) | c1.md |"))
    assert lc.gaps(lc.read_ledger(ledger.read_text()), tmp_path) == []
    assert lc.main([str(ledger), str(tmp_path)]) == 0
    ledger.write_text(LEDGER)
    assert lc.main([str(ledger), str(tmp_path)]) == 1


def test_pending_rows_are_gaps_unless_allowed(tmp_path: Path) -> None:
    (tmp_path / "b3.md").write_text("# B3\n")
    rows = lc.read_ledger("| 1 | \"error bars for free\" | b3.md |\n| 2 | \"heads\" | pending |\n")
    assert lc.gaps(rows, tmp_path) == ["row 2: pending; draft its note before the final send ('\"heads\"')"]
    assert lc.gaps(rows, tmp_path, allow_pending=True) == []
    assert lc.pending(rows) == [2]
