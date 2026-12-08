"""Spot the same error from an outside service coming back, and say "search it" before another retry.

WHY (StratSense, 2026-12-08): Azure answered `(CacheCapacityUnavailable) Balanced_B0 is not currently
available in North Europe due to insufficient capacity. Try an alternate SKU or region.` for about 90
minutes of scripted retries and worker loops. The error named the fix (another region) and one web
search confirmed it. Nothing in the setup turned "the same error again" into "look it up".

WHAT IT DOES. `signatures(text)` finds error codes in a tool's output (Azure CLI, AWS CLI, gcloud, JSON
error bodies: cloud command-line tools and APIs only) and how many times each occurs; codes carry
no request or correlation ids, so repeats match. `Tracker` keeps a per-session
count in a small JSON file; once a code has been seen `threshold` times without a web search since,
every further output that shows it gets the reminder. A WebSearch or WebFetch call clears the
session's codes.

Settings (environment, defaults = the values in force): REPEAT_ERROR_THRESHOLD (2),
REPEAT_ERROR_LOOP_MIN (3: copies inside one output that count as a retry loop), REPEAT_ERROR_STATE_DIR
(<config dir>/state/repeat_error), REPEAT_ERROR_KEEP_HOURS (48).
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

# Each pattern's group 1 is the code. Facts about each tool's error format, not settings.
PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "azure": [re.compile(r"ERROR:\s*\(([A-Za-z][\w.]{2,})\)"), re.compile(r"(?m)^Code:\s*([A-Za-z][\w.]{2,})\s*$")],
    "aws": [re.compile(r"An error occurred \(([\w.]{3,})\)")],
    "json": [re.compile(r'"error"\s*:\s*\{[^{}]{0,400}?"code"\s*:\s*"([A-Za-z][\w.]{2,})"')],
    "gcloud": [re.compile(r"ERROR:\s*\((gcloud[\w.]*)\)")],
}
# Deliberately not counted: Python tracebacks, HTTP status lines and curl exit codes. They repeat
# during ordinary local debugging (a failing script run twice, a local server's 500), where the next
# step is reading the code, not a web search.
SUGGESTION = re.compile(r"\b((?:Try|Consider|Use|Please use|Retry with|Switch to)\b[^.\n]{3,160}[.\n])")


@dataclass(frozen=True)
class Settings:
    threshold: int
    loop_min: int
    state_dir: Path
    keep_hours: float

    @staticmethod
    def from_env() -> Settings:
        config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
        return Settings(
            threshold=int(os.environ.get("REPEAT_ERROR_THRESHOLD", "2")),
            loop_min=int(os.environ.get("REPEAT_ERROR_LOOP_MIN", "3")),
            state_dir=Path(os.environ.get("REPEAT_ERROR_STATE_DIR") or config / "state" / "repeat_error"),
            keep_hours=float(os.environ.get("REPEAT_ERROR_KEEP_HOURS", "48")),
        )


def signatures(text: str) -> dict[str, int]:
    """Error codes in `text` and how many times each failure shows (max over one tool's patterns,
    so Azure's `ERROR: (X)` plus `Code: X` for ONE failure counts once)."""
    found: dict[str, int] = {}
    for kind, pats in PATTERNS.items():
        for pat in pats:
            counts: dict[str, int] = {}
            for m in pat.finditer(text):
                counts[f"{kind}:{m.group(1)}"] = counts.get(f"{kind}:{m.group(1)}", 0) + 1
            for sig, n in counts.items():
                found[sig] = max(found.get(sig, 0), n)
    return found


def suggestion(text: str, sig: str) -> str:
    """The error's own advice on the first line naming the code, if it has any ('Try another region')."""
    code = sig.split(":", 1)[1]
    for line in text.splitlines():
        if code in line:
            m = SUGGESTION.search(line)
            if m:
                return m.group(1).strip()[:160]
    return ""


class Tracker:
    """Per-session counts of error codes since the last web search."""

    def __init__(self, settings: Settings, session: str) -> None:
        self.settings = settings
        safe = re.sub(r"[^\w.-]", "_", session or "nosession")[:120]
        self.path = settings.state_dir / f"{safe}.json"

    def _load(self) -> dict[str, int]:
        try:
            return json.loads(self.path.read_text())
        except (OSError, ValueError):
            return {}

    def _save(self, counts: dict[str, int]) -> None:
        self.settings.state_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(counts))
        tmp.replace(self.path)
        cutoff = time.time() - self.settings.keep_hours * 3600
        for old in self.settings.state_dir.glob("*.json"):
            try:
                if old.stat().st_mtime < cutoff:
                    old.unlink()
            except OSError:
                pass

    def record(self, found: dict[str, int]) -> list[str]:
        """Add this output's codes; return those now at or past the threshold, worst first."""
        if not found:
            return []
        counts = self._load()
        for sig, n in found.items():
            # Within ONE call, fewer than loop_min copies are one failure seen once (two commands in a
            # line missing the same setting, 2026-12-08), not a retry loop.
            counts[sig] = counts.get(sig, 0) + (n if n >= self.settings.loop_min else 1)
        self._save(counts)
        due = [s for s in found if counts[s] >= self.settings.threshold]
        return sorted(due, key=lambda s: -counts[s])

    def count(self, sig: str) -> int:
        return self._load().get(sig, 0)

    def clear(self) -> list[str]:
        counts = self._load()
        if counts:
            self._save({})
        return sorted(counts)
