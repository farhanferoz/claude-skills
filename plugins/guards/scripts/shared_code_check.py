#!/usr/bin/env python3
r"""Refuses a push that writes a shared calculation again, or copies a block, whatever tool wrote the file. Standard library only.

What is shared stands in ``shared_code.toml`` at the top of the repository, the list that people and agents read before they write:

    leave_out = ["records/"]                                 # folders that neither half reads (frozen records)
    leave_out_functions = ["main", "*selftest*"]             # functions whose blocks are no copies: a script's own start, its self-test

    [[shared]]
    name = "safe write of a file"                            # the calculation
    use = "utils.checkpoint.atomic_write"                    # what to call
    home = ["package/utils/checkpoint.py"]                   # where it may be written; a folder ends with /
    rewrite = 'os\\.replace\\('                              # how a line that writes it again looks; left out: only read by people

Read is what the pushed commit (``PRE_COMMIT_TO_REF``, else ``HEAD``) adds since it left the main branch that ``origin/HEAD`` names. Old cases stop nobody: not a line that
only moved, nor a copy that stood before. Tests are left out. A block of 8 or more statements that stands twice is a copy (``dupcheck.py``, beside this file).
An exception is a line in the same file, with the owner's words and the date:

    [exceptions]
    "path.py: safe write of a file" = "..."
    "path.py: copied block" = "..."

Every run that decides something adds one line to ``log.tsv`` in ``$SHARED_CODE_CHECK_STATE`` (default ``~/.local/state/shared-code-check``).

    shared_code_check.py [--base REF] [--head REF] [--list FILE]     exit 1 and the remedy on a refusal
    shared_code_check.py --history 500 [--head REF] [--list FILE]    what it would have refused in the last commits with code; nothing is logged
"""

from __future__ import annotations

import argparse
import io
import os
import re
import subprocess
import sys
import tokenize
import tomllib
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from fnmatch import fnmatchcase
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dupcheck

LIST = "shared_code.toml"
STATE_VARIABLE = "SHARED_CODE_CHECK_STATE"
DEFAULT_STATE = Path("~/.local/state/shared-code-check")
PUSHED_VARIABLE = "PRE_COMMIT_TO_REF"
MAIN_POINTER = "refs/remotes/origin/HEAD"  # git's own name for the remote's main branch
COPY_NAME = "copied block"
DEFINITION = re.compile(r"^(?:async\s+)?(?:def|class)\s+(\w+)")
HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)")
TEXT_TOKENS = {tokenize.COMMENT, tokenize.STRING, getattr(tokenize, "FSTRING_MIDDLE", tokenize.STRING)}


class Half(StrEnum):
    """Which of the two checks found something."""

    REWRITE = "rewrite"
    COPY = "copy"


class Decision(StrEnum):
    """How a run ended, as the log says it."""

    PASSED = "pass"
    NO_LIST = "pass: no list"
    REFUSED = "refused"
    NOT_CHECKED = "refused: not checked"


class NotCheckedError(RuntimeError):
    """The push could not be read, so it does not pass."""


@dataclass(frozen=True)
class Shared:
    """One calculation of the list."""

    name: str
    use: str
    home: tuple[str, ...]
    rewrite: re.Pattern[str] | None

    def is_home(self, path: str) -> bool:
        """Whether ``path`` may hold it."""
        return any(path == home or (home.endswith("/") and path.startswith(home)) for home in self.home)


@dataclass(frozen=True)
class Settings:
    """A repository's list."""

    shared: tuple[Shared, ...]
    leave_out: tuple[str, ...]
    leave_out_functions: tuple[str, ...]
    exceptions: Mapping[str, object]

    def is_read(self, path: str) -> bool:
        """Whether either half looks at ``path``: Python, no test, no vendored or left-out folder."""
        return dupcheck.wanted(path, (), include_tests=False) and not any(f"/{folder}" in f"/{path}" for folder in self.leave_out)

    def places(self, clone: dupcheck.Clone) -> tuple[dupcheck.Occurrence, ...]:
        """Where ``clone`` stands, without the functions left out; ranges of one file that overlap are one place."""
        kept: list[dupcheck.Occurrence] = []
        for place in clone.occurrences:
            left_out = any(fnmatchcase(name, pattern) for name in place.scope.split(".") for pattern in self.leave_out_functions)
            if not left_out and not any(place.path == other.path and place.line <= other.end_line and other.line <= place.end_line for other in kept):
                kept.append(place)
        return tuple(kept)

    def words(self, key: str) -> str:
        """The owner's words for an exception; empty when there are none."""
        words = self.exceptions.get(key, "")
        return words.strip() if isinstance(words, str) else ""


@dataclass(frozen=True)
class Finding:
    """One thing the push may not do, unless the owner's words allow it."""

    half: Half
    keys: tuple[str, ...]  # the exceptions that would speak of it
    text: str  # where it is
    remedy: str


@dataclass(frozen=True)
class Line:
    """A line of a diff that the pattern of a calculation recognises."""

    path: str
    number: int
    text: str
    shared: Shared

    @property
    def moved_as(self) -> tuple[str, str]:
        """What stays the same when it only moves: a definition keeps its name whatever its head says, any other line its text."""
        definition = DEFINITION.match(self.text)
        return self.shared.name, definition[1] if definition else self.text


def read_list(text: str) -> Settings:
    """A list, or ``NotCheckedError`` saying what is wrong in it."""
    try:
        given = tomllib.loads(text)
        shared = tuple(Shared(s["name"], s["use"], tuple(s["home"]), re.compile(s["rewrite"]) if "rewrite" in s else None) for s in given.get("shared", []))
        settings = Settings(shared, tuple(given.get("leave_out", [])), tuple(given.get("leave_out_functions", [])), dict(given.get("exceptions", {})))
    except (tomllib.TOMLDecodeError, re.error, KeyError, TypeError, ValueError) as error:
        raise NotCheckedError(f"{LIST} cannot be read ({type(error).__name__}: {error}). Mend the file and push again.") from error
    if homeless := [s.name for s in settings.shared if s.rewrite and not s.home]:
        raise NotCheckedError(f"{LIST} has a pattern with no home to call, for: {', '.join(homeless)}. Give each its home, or drop its pattern.")
    return settings


def code_only(source: str) -> list[str]:
    """The lines of ``source`` with comments and the insides of strings blanked, so that a name in a description is no hit."""
    lines = source.split("\n")
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, SyntaxError):  # the linter says so; the file is read as it stands
        return lines
    blanked = list(lines)
    for token in tokens:
        if token.type not in TEXT_TOKENS:
            continue
        (first, start), (last, end) = token.start, token.end
        for row in range(first - 1, last):
            left = start if row == first - 1 else 0
            right = end if row == last - 1 else len(blanked[row])
            blanked[row] = blanked[row][:left] + " " * (right - left) + blanked[row][right:]
    return blanked


class Repository:
    """One git repository, read through git alone; every file and every list of copies is read once."""

    def __init__(self, folder: Path) -> None:
        """Finds the top of the repository that holds ``folder``."""
        self.top = folder
        self.top = Path(self.git("rev-parse", "--show-toplevel").strip())
        self._files: dict[tuple[str, str], dupcheck._FileStreams | None] = {}
        self._clones: dict[str, list[dupcheck.Clone]] = {}

    def git(self, *arguments: str, given: bytes | None = None) -> str:
        """What git prints; git failing raises, so that no push passes unread."""
        return self._git_bytes(*arguments, given=given).decode(errors="replace")

    def _git_bytes(self, *arguments: str, given: bytes | None = None) -> bytes:
        done = subprocess.run(["git", "-C", str(self.top), "-c", "core.quotePath=false", *arguments], input=given, capture_output=True, check=False)
        if done.returncode:
            raise NotCheckedError(f"`git {' '.join(arguments)}` failed: {done.stderr.decode(errors='replace').strip()}. Run `git fetch origin` and push again.")
        return done.stdout

    def main_branch(self) -> str:
        """The remote's main branch."""
        try:
            return self.git("symbolic-ref", "--quiet", MAIN_POINTER).strip()
        except NotCheckedError as error:
            raise NotCheckedError("origin does not say which branch is its main one. Run `git fetch origin` and `git remote set-head origin --auto`, then push again.") from error

    def text(self, commit: str, path: str) -> str | None:
        """A file as ``commit`` holds it; ``None`` when it holds no such file."""
        if not self.git("ls-tree", "--full-tree", "--name-only", commit, "--", path):
            return None
        return self.git("show", f"{commit}:{path}")

    def blobs(self, names: list[str]) -> list[str]:
        """The contents of many blobs, asked of one git process."""
        out = self._git_bytes("cat-file", "--batch", given="".join(f"{name}\n" for name in names).encode())
        texts, at = [], 0
        for _name in names:
            end = out.index(b"\n", at)
            size = int(out[at:end].split()[-1])
            texts.append(out[end + 1 : end + 1 + size].decode(errors="replace"))
            at = end + size + 2
        return texts

    def clones(self, commit: str, settings: Settings) -> list[dupcheck.Clone]:
        """The copied blocks of ``commit``; one run reads one list."""
        if (known := self._clones.get(commit)) is not None:
            return known
        entries = (entry.split("\t", 1) for entry in self.git("ls-tree", "-r", "-z", "--full-tree", commit).split("\0") if entry)
        files = [(path, meta.split()[2]) for meta, path in entries if meta.split()[1] == "blob" and settings.is_read(path)]
        unread = [file for file in files if file not in self._files]
        for (path, blob), source in zip(unread, self.blobs([blob for _path, blob in unread]), strict=True):
            self._files[path, blob] = dupcheck.tokenise(path, source)
        clones = dupcheck.find_clones([streams for file in files if (streams := self._files[file])])
        found = [replace(clone, occurrences=places) for clone in clones if len(places := settings.places(clone)) >= dupcheck.MIN_COPIES]
        self._clones[commit] = found
        return found

    def changed(self, base: str, head: str) -> tuple[set[str], dict[str, str]]:
        """The files of ``head`` that the change touched, and the old name of each renamed one with its new name."""
        fields = self.git("diff", "--name-status", "-z", "--find-renames", base, head, "--", "*.py").split("\0")[:-1]
        touched, renamed, at = set(), {}, 0
        while at < len(fields):
            status = fields[at][0]
            paths = fields[at + 1 : at + (3 if status in "RC" else 2)]
            if status != "D":
                touched.add(paths[-1])
            if status == "R":
                renamed[paths[0]] = paths[1]
            at += 1 + len(paths)
        return touched, renamed

    def diff_lines(self, base: str, head: str) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
        """The added and the removed lines of Python files, each as (path, line number)."""
        out = self.git("diff", "-U0", "--no-color", "--no-ext-diff", "--no-textconv", "--find-renames", "--src-prefix=a/", "--dst-prefix=b/", base, head, "--", "*.py")
        added: list[tuple[str, int]] = []
        removed: list[tuple[str, int]] = []
        old_path, new_path, old_at, new_at, in_hunk = "", "", 0, 0, False
        for line in out.split("\n"):
            if line.startswith("diff --git "):
                in_hunk = False
            elif hunk := HUNK.match(line):
                old_at, new_at, in_hunk = int(hunk[1]), int(hunk[2]), True
            elif not in_hunk:
                if line.startswith("--- "):
                    old_path = line[6:].rstrip("\t")
                elif line.startswith("+++ "):
                    new_path = line[6:].rstrip("\t")
            elif line.startswith("+"):
                added.append((new_path, new_at))
                new_at += 1
            elif line.startswith("-"):
                removed.append((old_path, old_at))
                old_at += 1
        return added, removed


def recognised(repository: Repository, commit: str, places: list[tuple[str, int]], settings: Settings) -> list[Line]:
    """Which of these lines of ``commit`` write a shared calculation outside its home."""
    texts: dict[str, tuple[list[str], list[str]]] = {}
    found = []
    for path, number in places:
        if not settings.is_read(path):
            continue
        if path not in texts:
            source = repository.text(commit, path) or ""
            texts[path] = source.split("\n"), code_only(source)
        raw, code = texts[path]
        found += [Line(path, number, raw[number - 1].strip(), one) for one in settings.shared
                  if one.rewrite and not one.is_home(path) and one.rewrite.search(code[number - 1].strip())]
    return found


def rewrites(repository: Repository, base: str, head: str, settings: Settings) -> list[Finding]:
    """The added lines that write a shared calculation again; a removed line of the same kind makes an added one a move."""
    added, removed = repository.diff_lines(base, head)
    gone = Counter(line.moved_as for line in recognised(repository, base, removed, settings))
    found = []
    for line in recognised(repository, head, added, settings):
        if gone[line.moved_as]:
            gone[line.moved_as] -= 1
            continue
        remedy = f"call {line.shared.use} (in {', '.join(line.shared.home)}) instead"
        found.append(Finding(Half.REWRITE, (f"{line.path}: {line.shared.name}",), f"{line.path}:{line.number} writes the {line.shared.name} again\n    {line.text}", remedy))
    return found


def copies(repository: Repository, base: str, head: str, settings: Settings) -> list[Finding]:
    """The copied blocks of ``head`` that a touched file holds and that are not old.

    Old is a block whose content stood in at least as many places before, or whose functions already held a copy between them: an edit inside an old copy is no new one.
    """
    touched, renamed = repository.changed(base, head)
    if not any(settings.is_read(path) for path in touched):
        return []
    now = [clone for clone in repository.clones(head, settings) if touched & {o.path for o in clone.occurrences}]
    if not now:
        return []
    stood: Counter[tuple[int, int]] = Counter()
    held: list[Counter[tuple[str, str]]] = []
    for clone in repository.clones(base, settings):
        stood[clone.signature] = max(stood[clone.signature], len(clone.occurrences))
        held.append(Counter((renamed.get(o.path, o.path), o.scope) for o in clone.occurrences))
    found = []
    for clone in now:
        places = Counter((o.path, o.scope) for o in clone.occurrences)
        if stood[clone.signature] >= len(clone.occurrences) or any(places <= old for old in held):
            continue
        where = " = ".join(f"{o.path}:{o.line}-{o.end_line} ({o.scope})" for o in clone.occurrences)
        untouched = [o for o in clone.occurrences if o.path not in touched]
        keep = f"call the one that stands at {untouched[0]}" if untouched else f"keep one of them, {clone.occurrences[0]},"
        keys = tuple(dict.fromkeys(f"{o.path}: {COPY_NAME}" for o in clone.occurrences if o.path in touched))
        found.append(Finding(Half.COPY, keys, f"copied block of {clone.statements} statements: {where}",
                             f"{keep} from every place; where both need it, move it to the shared code"))
    return found


def check(repository: Repository, base: str, head: str, settings: Settings) -> tuple[list[Finding], list[tuple[Finding, str]]]:
    """Both halves from ``base`` to ``head``: what is refused, and what the owner's words allow, with the exception used."""
    refused, allowed = [], []
    for finding in rewrites(repository, base, head, settings) + copies(repository, base, head, settings):
        key = next((key for key in finding.keys if settings.words(key)), None)
        if key is None:
            refused.append(finding)
        else:
            allowed.append((finding, key))
    return refused, allowed


def log(decision: Decision, *fields: str) -> None:
    """One line for one decision. A log that cannot be written is said and does not change the decision."""
    folder = Path(os.environ.get(STATE_VARIABLE) or DEFAULT_STATE).expanduser()
    line = "\t".join(" ".join(field.split()) for field in (datetime.now(UTC).isoformat(timespec="seconds"), decision, *fields))
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / "log.tsv").open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError as error:
        print(f"shared-code check: this decision could not be logged ({error}).", file=sys.stderr)


def push(repository: Repository, base: str | None, head: str, list_file: Path | None) -> int:
    """The check of one push: prints, logs and returns the exit code."""
    where = [str(repository.top)]
    try:
        head = repository.git("rev-parse", "--verify", f"{head}^{{commit}}").strip()
        where.append(head)
        text = list_file.read_text(encoding="utf-8") if list_file else repository.text(head, LIST)
        if text is None:
            print(f"shared-code check: passed, this repository has no {LIST}.")
            log(Decision.NO_LIST, *where)
            return 0
        settings = read_list(text)
        base = repository.git("merge-base", base or repository.main_branch(), head).strip()
        where.append(base)
        refused, allowed = check(repository, base, head, settings)
    except NotCheckedError as error:
        print(f"shared-code check: REFUSED, nothing was checked. {error}")
        log(Decision.NOT_CHECKED, *where, str(error))
        return 1
    for finding, key in allowed:
        print(f"allowed by the owner ({key}: {settings.words(key)}): {finding.text}")
    for finding in refused:
        unsaid = [key for key in finding.keys if key in settings.exceptions]
        note = f"\n    The entry for {unsaid[0]} has none of the owner's words, so it allows nothing." if unsaid else ""
        print(f"REFUSED: {finding.text}\n    Instead: {finding.remedy}.{note}")
    if refused:
        print("If the shared code does not fit, widen it there. If this is not the same calculation or not a copy, ask the owner.")
    else:
        print("shared-code check: passed.")
    seen = "; ".join(f"{finding.half}: {finding.text.splitlines()[0]}" for finding in refused)
    used = "; ".join(f"{key} = {settings.words(key)}" for _finding, key in allowed)
    log(Decision.REFUSED if refused else Decision.PASSED, *where, f"refused {len(refused)}: {seen}", f"exceptions used {len(allowed)}: {used}")
    return int(bool(refused))


def history(repository: Repository, commits: int, head: str, list_file: Path | None) -> int:
    """What would have been refused: rewrites in each of the last commits with code, copies in each step of the main line over the same time."""
    text = list_file.read_text(encoding="utf-8") if list_file else repository.text(head, LIST)
    if text is None:
        raise NotCheckedError(f"There is no {LIST} at {head}; name one with --list.")
    settings = read_list(text)
    written = [line.split() for line in repository.git("log", "--no-merges", "--format=%H %P %cs %ct", f"-{commits}", head, "--", "*.py").splitlines()]
    steps = [line.split() for line in repository.git("log", "--first-parent", "--format=%H %P %cs %ct", f"--since=@{min(int(row[-1]) for row in written)}", head).splitlines()]
    for half, rows, find in ((Half.REWRITE, written, rewrites), (Half.COPY, steps, copies)):
        refused, lines, read = 0, 0, 0
        for row in rows:
            if len(row) < 4:  # the first commit of all has nothing before it
                continue
            read += 1
            found = find(repository, row[1], row[0], settings)
            refused += bool(found)
            lines += len(found)
            for finding in found:
                print(f"{half} {row[0][:8]} {row[-2]} | {' | '.join(part.strip() for part in finding.text.splitlines())}")
        print(f"{half}: {refused} of {read} {'commits' if half is Half.REWRITE else 'steps of the main line'} refused, {lines} findings")
    return 0


def main(argv: list[str] | None = None) -> int:
    """The command line (module docstring)."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", help=f"compare from where the head left this; default: {MAIN_POINTER}")
    parser.add_argument("--head", default=os.environ.get(PUSHED_VARIABLE) or "HEAD")
    parser.add_argument("--history", type=int, metavar="COMMITS")
    parser.add_argument("--list", type=Path, help="a list to try, in place of the repository's own")
    given = parser.parse_args(argv)
    try:
        repository = Repository(Path.cwd())
        if given.history:
            return history(repository, given.history, given.head, given.list)
    except NotCheckedError as error:
        print(f"shared-code check: REFUSED, nothing was checked. {error}")
        log(Decision.NOT_CHECKED, str(Path.cwd()), str(error))
        return 1
    return push(repository, given.base, given.head, given.list)


if __name__ == "__main__":
    sys.exit(main())
