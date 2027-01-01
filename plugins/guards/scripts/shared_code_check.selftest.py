#!/usr/bin/env python3
"""Self-test of shared_code_check.py on toy git repositories: both halves red and green, and each mended fault. Seconds.

shared_code_check.selftest.py [FOLDER OF THE SCRIPTS]     default: the folder of this file; exit 1 on any failure
"""

# ruff: noqa: D102, D103 -- a test: case names say what they check
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

HERE = Path(sys.argv[1] if len(sys.argv) > 1 else __file__).resolve()
SCRIPT = (HERE if HERE.is_dir() else HERE.parent) / "shared_code_check.py"

LIST_TEXT = """
leave_out = ["records/"]
leave_out_functions = ["main", "*selftest*"]

[[shared]]
name = "safe write of a file"
use = "lib.safe.atomic_write"
home = ["lib/safe.py"]
rewrite = 'os\\.replace\\('
"""
BLOCK = """
def {name}(rows, limit):
    kept = []
    total = 0
    for row in rows:
        if row > limit:
            continue
        kept.append(row * 2)
        total += row
    mean = total / max(len(kept), 1)
    spread = [value - mean for value in kept]
    spread.sort()
    return mean, spread
"""
FIELDS = """
from dataclasses import dataclass, field


@dataclass
class {name}:
""" + "".join(f"    f{i}: list = field(default_factory=list)\n" for i in range(10))
WRITE = "import os\n\n\ndef save(a, b):\n    os.replace(a, b)\n"


@dataclass(frozen=True)
class Toy:
    """One toy repository and its log folder."""

    top: Path
    state: Path

    def git(self, *arguments: str) -> str:
        done = subprocess.run(["git", "-C", str(self.top), *arguments], capture_output=True, text=True, check=True, env=self.environment())
        return done.stdout.strip()

    def environment(self, **extra: str) -> dict[str, str]:
        kept = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PRE_COMMIT"))}
        who = {f"GIT_{role}_{what}": "toy@example.invalid" for role in ("AUTHOR", "COMMITTER") for what in ("NAME", "EMAIL")}
        return kept | who | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "SHARED_CODE_CHECK_STATE": str(self.state)} | extra

    def commit(self, files: dict[str, str | None]) -> str:
        """Writes (or, for ``None``, removes) files and commits them."""
        for path, text in files.items():
            file = self.top / path
            if text is None:
                file.unlink()
            else:
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "--allow-empty", "-qm", "toy")
        return self.git("rev-parse", "HEAD")

    def publish(self, branch: str = "main") -> None:
        """Makes HEAD the remote's main branch, then works on a branch beside it."""
        self.git("update-ref", f"refs/remotes/origin/{branch}", "HEAD")
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", f"refs/remotes/origin/{branch}")

    def check(self, *arguments: str, **environment: str) -> tuple[int, str]:
        done = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), *arguments], cwd=self.top, capture_output=True, text=True, check=False, env=self.environment(**environment))
        return done.returncode, done.stdout + done.stderr

    def log(self) -> list[str]:
        file = self.state / "log.tsv"
        return file.read_text(encoding="utf-8").splitlines() if file.exists() else []


def toy(files: dict[str, str | None], *, listed: str | None = LIST_TEXT, branch: str = "main", published: bool = True) -> Toy:
    folder = Path(tempfile.mkdtemp(dir=ROOT))
    repo = Toy(folder / "repo", folder / "state")
    repo.top.mkdir()
    repo.git("init", "-q", "-b", branch)
    repo.commit(files | ({"shared_code.toml": listed} if listed is not None else {}))
    if published:
        repo.publish(branch)
    repo.git("checkout", "-q", "-b", "work")
    return repo


def expect(result: tuple[int, str], code: int, *words: str) -> None:
    got, out = result
    missing = [word for word in words if word not in out]
    assert got == code, out
    assert not missing, f"missing {missing}\n{out}"


def rewrite_red_and_green() -> None:
    repo = toy({"a.py": "x = 1\n"})
    repo.commit({"a.py": WRITE})
    result = repo.check()
    expect(result, 1, "a.py:5 writes the safe write of a file again", "lib.safe.atomic_write", "lib/safe.py")
    assert not [word for word in ("--no-verify", "SKIP=", "--list", "SHARED_CODE_CHECK") if word in result[1]], result[1]
    assert repo.log()[-1].split("\t")[1] == "refused"
    repo.commit({"a.py": "x = 2\n", "lib/safe.py": WRITE, "records/old.py": WRITE, "tests/test_a.py": WRITE,
                 "b.py": '"""os.replace( is not used here."""\n# os.replace(a, b)\ns = f"os.replace( {1}"\n'})
    expect(repo.check(), 0, "shared-code check: passed")
    assert repo.log()[-1].split("\t")[1] == "pass"


def diff_prefix_settings_change_nothing() -> None:
    repo = toy({"a.py": "x = 1\n"})
    repo.git("config", "diff.noprefix", "true")
    repo.git("config", "diff.mnemonicprefix", "true")
    repo.commit({"pkg/a.py": WRITE})
    expect(repo.check(), 1, "pkg/a.py:5")


def moved_lines_pass() -> None:
    repo = toy({"a.py": WRITE})
    repo.commit({"a.py": "x = 1\n", "b.py": WRITE.replace("def save(a, b)", "def save(a, b, c=0)")})
    expect(repo.check(), 0, "passed")


def copy_red_and_green() -> None:
    repo = toy({"a.py": BLOCK.format(name="one")})
    repo.commit({"b.py": BLOCK.format(name="two")})
    expect(repo.check(), 1, "copied block of", "a.py:", "b.py:", "call the one that stands at a.py")
    repo.commit({"b.py": None, "c.py": FIELDS.format(name="One"), "d.py": FIELDS.format(name="Two")})
    expect(repo.check(), 0, "passed")


def functions_left_out_hold_no_copies() -> None:
    repo = toy({"a.py": BLOCK.format(name="main")})
    repo.commit({"b.py": BLOCK.format(name="main"), "c.py": BLOCK.format(name="_selftest_rows")})
    expect(repo.check(), 0, "passed")
    repo.commit({"d.py": BLOCK.format(name="domain"), "e.py": BLOCK.format(name="rows_kept")})  # two places besides the ones left out
    result = repo.check()
    expect(result, 1, "d.py:", "e.py:")
    assert "a.py" not in result[1], result[1]


def old_copies_stop_nobody_and_a_third_is_refused() -> None:
    repo = toy({"a.py": BLOCK.format(name="one"), "b.py": BLOCK.format(name="two")})
    repo.commit({"a.py": BLOCK.format(name="one").replace("return mean, spread", "return mean, spread, total")})
    expect(repo.check(), 0, "passed")
    repo.git("mv", "b.py", "renamed.py")
    repo.commit({})
    expect(repo.check(), 0, "passed")
    third = toy({"a.py": BLOCK.format(name="one"), "b.py": BLOCK.format(name="two")})
    third.commit({"c.py": BLOCK.format(name="three")})
    expect(third.check(), 1, "copied block of", "c.py:")


def stale_branch_is_read_from_the_merge_base() -> None:
    repo = toy({"a.py": WRITE})
    repo.commit({"b.py": "x = 1\n"})
    repo.git("checkout", "-q", "main")
    repo.commit({"a.py": "x = 1\n"})
    repo.publish()
    repo.git("checkout", "-q", "work")
    expect(repo.check(), 0, "passed")


def pushed_commit_is_read_and_master_is_not_assumed() -> None:
    repo = toy({"a.py": "x = 1\n"}, branch="trunk")
    repo.commit({"a.py": WRITE})
    dirty = repo.git("rev-parse", "HEAD")
    repo.git("checkout", "-q", "-b", "clean", "trunk")
    expect(repo.check(), 0, "passed")
    expect(repo.check(PRE_COMMIT_TO_REF=dirty), 1, "a.py:5")


def missing_base_and_bad_list_refuse() -> None:
    repo = toy({"a.py": "x = 1\n"}, published=False)
    expect(repo.check(), 1, "REFUSED, nothing was checked", "git fetch")
    assert repo.log()[-1].split("\t")[1] == "refused: not checked"
    expect(repo.check("--base", "origin/gone"), 1, "git fetch")
    broken = toy({"a.py": "x = 1\n"}, listed="[[shared]\n")
    expect(broken.check(), 1, "shared_code.toml cannot be read")


def no_list_passes_with_one_line() -> None:
    repo = toy({"a.py": "x = 1\n"}, listed=None, published=False)
    result = repo.check()
    expect(result, 0, "passed, this repository has no shared_code.toml")
    assert len(result[1].strip().splitlines()) == 1, result[1]
    assert repo.log()[-1].split("\t")[1] == "pass: no list"


def plain_hook_reads_every_ref() -> None:
    repo = toy({"a.py": "x = 1\n"})
    clean = repo.git("rev-parse", "HEAD")
    dirty = repo.commit({"a.py": WRITE})
    hook = SCRIPT.with_name("shared_code_pre_push.sh")
    zero = "0" * 40
    for shas, code in (((clean,), 0), ((clean, dirty), 1), ((zero,), 0)):
        sent = "".join(f"refs/heads/b{i} {sha} refs/heads/b{i} {zero}\n" for i, sha in enumerate(shas))
        done = subprocess.run([str(hook)], input=sent, cwd=repo.top, capture_output=True, text=True, check=False, env=repo.environment())
        assert done.returncode == code, done.stderr


def exceptions_need_words_and_are_printed() -> None:
    repo = toy({"a.py": "x = 1\n"})
    entry = LIST_TEXT + '\n[exceptions]\n"a.py: safe write of a file" = "{words}"\n'
    repo.commit({"a.py": WRITE, "shared_code.toml": entry.format(words=" ")})
    expect(repo.check(), 1, "none of the owner's words")
    repo.commit({"shared_code.toml": entry.format(words="yes, toy date")})
    expect(repo.check(), 0, "allowed by the owner (a.py: safe write of a file: yes, toy date)")
    assert "exceptions used 1" in repo.log()[-1]


CASES: tuple[Callable[[], None], ...] = (
    rewrite_red_and_green, diff_prefix_settings_change_nothing, moved_lines_pass, copy_red_and_green, functions_left_out_hold_no_copies,
    old_copies_stop_nobody_and_a_third_is_refused,
    stale_branch_is_read_from_the_merge_base, pushed_commit_is_read_and_master_is_not_assumed, missing_base_and_bad_list_refuse, no_list_passes_with_one_line,
    exceptions_need_words_and_are_printed, plain_hook_reads_every_ref,
)

if __name__ == "__main__":
    failed = 0
    with tempfile.TemporaryDirectory() as scratch:
        ROOT = scratch
        for case in CASES:
            try:
                case()
                print(f"ok    {case.__name__}")
            except (AssertionError, IndexError, subprocess.CalledProcessError) as error:
                failed += 1
                print(f"FAIL  {case.__name__}: {str(error)[:600]}")
    print(f"{len(CASES) - failed} of {len(CASES)} passed")
    sys.exit(bool(failed))
