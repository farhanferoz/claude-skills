"""A script that is ssh to one fixed host is read like ssh, once its name is in the user's own list."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugins/guards/hooks/lib"))
import command_words  # noqa: E402


def _names(text: str) -> list[str]:
    return [command.name for command in command_words.commands(text)]


def test_only_a_listed_wrapper_has_its_remote_command_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    assert "sbatch" not in _names("node1 'cd x && sbatch job.sh'")
    listing = tmp_path / ".claude/config/ssh_wrappers"
    listing.parent.mkdir(parents=True)
    listing.write_text("# mine\nnode1\n")
    assert "sbatch" in _names("node1 'cd x && sbatch job.sh'")
    assert "sbatch" not in _names("node2 'sbatch job.sh'")
