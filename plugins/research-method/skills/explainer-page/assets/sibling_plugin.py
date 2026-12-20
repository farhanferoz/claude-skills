"""Where another plugin of this marketplace keeps its files, in a clone of the repository and in an installed cache."""

from __future__ import annotations

from pathlib import Path

#: This plugin's own folder (a layout fact: <plugin>/skills/<skill>/assets/<this file>).
_PLUGIN = Path(__file__).resolve().parents[3]


def version_order(folder: Path) -> tuple[list[int], float]:
    """Sorts installed versions: by the numbers in the folder's name, then by age for names without any (a commit's)."""
    numbers = folder.name.split(".")
    return [int(n) for n in numbers] if all(n.isdecimal() for n in numbers) else [], folder.stat().st_mtime


def sibling_plugin(name: str, inside: str, plugin: Path = _PLUGIN) -> Path:
    """`inside` of the plugin `name`: beside this one in a clone (plugins/<name>/), or in its newest installed version
    (<marketplace>/<name>/<version>/). The clone's path, which does not exist, when the plugin is in neither."""
    clone = plugin.parent / name / inside
    versions = [v for v in (plugin.parent.parent / name).glob("*") if (v / inside).exists()]
    if clone.exists() or not versions:
        return clone
    return max(versions, key=version_order) / inside
