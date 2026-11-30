"""share_note.lua: the sharing rule for notes posted as attachments (30 Nov 2026).

A shared note links only to the web or to documents attached beside it; disk links live only in the internal
section, which sharing drops. These tests run the real pandoc filter on small notes and read its Markdown output.
"""
import os
from pathlib import Path
import subprocess
import tempfile

FILTER = str(Path(__file__).resolve().parent.parent / "plugins/research-report/skills/research-report/assets/share_note.lua")

NOTE = """# Plan

See the [rollout note](https://example.org/report.md#c6-realism), [lesson 4](#lessons) and our
[FNO note](fno_in_one_page.md), and the [handover](../../deep/dir/handover.md).

## Lessons

Text.

## Internal sources

- [extracts](extracts.md), [a script](figures/make.py)

### A subsection of the internal part

- [another](other.md)

## After

Kept.
"""


def run(note: str, *attached: str, label: str | None = None) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "note.md")
        with open(path, "w") as fh:
            fh.write(note)
        meta = [arg for name in attached for arg in ("-M", f"attached={name}")]
        if label:
            meta += ["-M", f"attached-label={label}"]
        return subprocess.run(
            ["pandoc", path, "--lua-filter", FILTER, *meta, "-t", "markdown"],
            capture_output=True, text=True, check=False,
        )


def test_internal_section_dropped_with_its_subsections_only():
    out = run(NOTE, "fno_in_one_page.md", "handover.md")
    assert out.returncode == 0, out.stderr
    assert "Internal sources" not in out.stdout
    assert "another" not in out.stdout  # the subsection under the dropped heading goes too
    assert "Kept." in out.stdout  # the next same-level section stays
    assert "dropped section 'Internal sources'" in out.stderr


def test_attached_links_become_text_and_web_links_stay():
    out = run(NOTE, "fno_in_one_page.md", "handover.md")
    assert out.returncode == 0, out.stderr
    assert "FNO note (attached)" in out.stdout
    assert "handover (attached)" in out.stdout
    assert "https://example.org/report.md#c6-realism" in out.stdout
    assert "kept link #lessons" in out.stderr
    relabelled = run(NOTE, "fno_in_one_page.md", "handover.md", label="(in Research Notes)")
    assert "FNO note (in Research Notes)" in relabelled.stdout


def test_disk_link_left_in_the_body_is_refused_by_name():
    out = run(NOTE, "fno_in_one_page.md")  # the handover is not attached
    assert out.returncode != 0
    assert "../../deep/dir/handover.md" in out.stderr
    assert "Attach the document" in out.stderr


def test_plain_private_path_refused_shared_cluster_path_kept():
    note = "# N\n\nModels on the cluster in `/projects/team/runs/`. Script `/home/someone/dev/x.py` and ~/cache/y.\n"
    out = run(note)
    assert out.returncode != 0
    assert "/home/someone/dev/x.py" in out.stderr and "~/cache/y." in out.stderr
    assert "/projects/team/runs/" not in out.stderr.split("left:")[1]
    ok = run("# N\n\nModels on the cluster in `/projects/team/runs/` and `src/package/x.py`.\n")
    assert ok.returncode == 0, ok.stderr
