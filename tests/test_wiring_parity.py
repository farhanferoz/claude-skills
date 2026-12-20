"""Each plugin's hooks.json registers its hooks exactly as a maintainer's own settings.json does.

The maintainer's machine runs these files through symlinks registered in settings.json; colleagues run them as
plugins. This test keeps the two wirings from drifting. Point PARITY_SETTINGS at that settings.json to run it.
"""

import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
# Default-on where a maintainer's settings exist (same reason as the standard's check below).
_DEFAULT_SETTINGS = Path.home() / ".claude" / "settings.json"
SETTINGS = os.environ.get("PARITY_SETTINGS") or (
    str(_DEFAULT_SETTINGS) if _DEFAULT_SETTINGS.is_file() else None)

# Shipped as files but deliberately not switched on for colleagues, each with its reason.
MAINTAINER_ONLY = {
    "worktree_location_guard.sh": "built around the maintainer's own synced development folder",
}

# Switched on for colleagues but no longer on the maintainer's machine, each with its reason.
COLLEAGUES_ONLY = {
    "self_match_kill_guard.sh": "Claude Code 2.1.348 fixed the cause on Linux; older versions still need it",
}


def _regs(hooks: dict) -> set[tuple[str, str, str]]:
    out = set()
    for event, groups in hooks.items():
        for group in groups:
            for handler in group.get("hooks", []):
                script = next((t for t in handler.get("command", "").replace('"', " ").split() if "/hooks/" in t), "")
                if script:
                    out.add((event, group.get("matcher", ""), Path(script).name))
    return out


@pytest.mark.skipif(not SETTINGS, reason="set PARITY_SETTINGS to a settings.json that wires these hooks")
def test_plugin_wiring_matches_the_settings_wiring() -> None:
    settings = _regs(json.loads(Path(SETTINGS).read_text()).get("hooks", {}))
    problems = []
    for hooks_json in sorted(ROOT.glob("plugins/*/hooks/hooks.json")):
        plugin = _regs(json.loads(hooks_json.read_text())["hooks"])
        shipped = {p.name for p in hooks_json.parent.iterdir()}
        problems += [f"{hooks_json.parent.parent.name}: {r} not in settings" for r in plugin - settings
                     if hooks_json.parent.parent.name != "coding-standard" and r[2] not in COLLEAGUES_ONLY]
        problems += [f"{hooks_json.parent.parent.name}: settings wires {r}, plugin does not"
                     for r in settings - plugin if r[2] in shipped and r[2] not in MAINTAINER_ONLY]
    assert not problems, "\n".join(problems)


# A maintainer's machine checks its installed copy by default (2026-11-29: the check was opt-in, nothing set
# the variable, and the installed standard drifted 1,125 bytes ahead of the published one unseen); a machine
# without one (CI, a colleague) skips.
_DEFAULT_STANDARD = Path.home() / ".claude" / "rules" / "coding-standards.md"
INSTALLED_STANDARD = os.environ.get("PARITY_STANDARD") or (
    str(_DEFAULT_STANDARD) if _DEFAULT_STANDARD.is_file() else None)


@pytest.mark.skipif(not INSTALLED_STANDARD, reason="set PARITY_STANDARD to an installed copy of the coding standard")
def test_installed_coding_standard_is_the_published_one() -> None:
    """Claude Code does not load a rules file through a symlink that leaves the working directory (memory.md,
    "Share rules across projects with symlinks"), so a maintainer's ~/.claude/rules holds an installed copy. It must
    stay byte-identical to this one: edit the copy here, then reinstall."""
    published = (ROOT / "plugins/coding-standard/reference/coding-standards.md").read_bytes()
    assert Path(INSTALLED_STANDARD).read_bytes() == published, "installed standard drifted; edit the published copy"
