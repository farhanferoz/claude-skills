"""The review panel builds what its roster needs: one technical assessor alone, or a full panel with its rulings."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ASSEMBLE = Path(__file__).resolve().parent.parent / "plugins/review-panel/skills/review-panel/scripts/assemble.py"
REVIEWER = "| {} | Claude, agent `general-purpose` | high | engineering | Runs GPU nodes. |\n"
CONFIG = """## PROFILE

hpc_technical_assessment

## FUNDER_CALL

A call

## FUNDER_TEXT

The rules.

## SECTION_MAP

- all

## ROSTER

| ID | Runs on | Effort | Field | Background |
|---|---|---|---|---|
"""


def assemble(folder: Path, config: str) -> subprocess.CompletedProcess[str]:
    (folder / "pack").mkdir()
    documents = []
    for name, is_evidence in (("records.md", True), ("form.md", False)):
        path = folder / "pack" / name
        path.write_text(f"This is {name}.")
        documents.append({"label": name, "pages": 1, "pdf": str(path), "txt": str(path), "cli_text": str(path),
                          "evidence": is_evidence})
    (folder / "pack" / "manifest.json").write_text(json.dumps(documents))
    (folder / "pack" / "placeholders_found.md").write_text("none")
    (folder / "run_config.md").write_text(config)
    return subprocess.run([sys.executable, str(ASSEMBLE), str(folder / "run_config.md"), str(folder)],
                          capture_output=True, text=True, check=False)


def test_one_assessor_needs_no_rulings_and_no_moderator(tmp_path: Path) -> None:
    done = assemble(tmp_path, CONFIG + REVIEWER.format("R1"))
    assert done.returncode == 0, done.stderr
    assert [step["id"] for step in json.loads((tmp_path / "plan.json").read_text())] == ["R1"]


@pytest.mark.parametrize("extra", [REVIEWER.format("R2"), "\n## RULINGS_FILE\n\n/rulings.md\n"])
def test_a_panel_or_a_rulings_file_still_needs_all_its_fields(tmp_path: Path, extra: str) -> None:
    done = assemble(tmp_path, CONFIG + REVIEWER.format("R1") + extra)
    assert done.returncode != 0
    assert "unfilled fields" in done.stderr


@pytest.mark.parametrize("runs_on", ["Claude, agent `general-purpose`", "Gemini, through agy"])
def test_our_own_records_are_listed_apart_from_the_application(tmp_path: Path, runs_on: str) -> None:
    done = assemble(tmp_path, CONFIG + REVIEWER.format("R1").replace("Claude, agent `general-purpose`", runs_on))
    assert done.returncode == 0, done.stderr
    prompt = (tmp_path / "prompts" / "R1.md").read_text()
    assert prompt.index("form.md") < prompt.index("NOT PART OF THE APPLICATION") < prompt.index("records.md")


def test_a_run_without_reviewers_is_refused(tmp_path: Path) -> None:
    assert "has no reviewer" in assemble(tmp_path, CONFIG).stderr
