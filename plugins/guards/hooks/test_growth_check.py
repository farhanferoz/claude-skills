"""Commit-message checks for `git commit` (called by commit_provenance_guard.sh, PreToolUse Bash): test growth,
and a fix's recurrence search (both read the one message, in one process).

A commit that adds tests must say why: a line `Tests: +N, <the defect the new tests catch that no existing test
does>` in its message. Owner, 2026-10-18: test proliferation "is just a complete waste of time"; it kept recurring
in every project because each task adds tests and nothing ever counts the total. The check fires only on a commit
whose tests grow, so it costs nothing on the others.

What counts: test functions in test files (Python `def test_`, Go `func Test`, JS/TS `it(`/`test(` in
*.test.* / *.spec.*, bats `@test`, pgTAP `select is(` in *.test.sql), against the commit being built on (HEAD, or HEAD's parent for --amend), over
the files the commit will include, each read as the commit will take it (owner, 2026-11-21: a commit that names
its files was charged for another session's uncommitted tests in files it does not include):
  - pathspecs given (`git commit -- <paths>`, `git commit <paths>`): only the changed files they match (exact path,
    directory, glob, `.`), from the working tree; `-i/--include` adds the staged files (from the index);
  - `-a/--all`: every changed tracked file, from the working tree;
  - otherwise: the staged files, from the index.
The guard runs before the command, so a `git add` earlier in the same command has not happened yet: the files it
takes in (by path, glob, directory, `.`, -A/--all, -u) join the set, from the working tree. An untracked file counts
only when the same command `git add`s it (owner, 2026-11-03). A command that cannot be parsed counts the whole working
tree (it over-counts rather than misses). A merge needs no reason (its tests were justified on their
branch), but the limit holds for it (owner, 2026-12-28).

A limit on the total (2026-12-27): a reason for each commit held nothing back. In one repository 634 of 1,416
commits in five weeks raised the number, by 1 in the middle and 1,849 in all, each with its reason; 24 lowered it.
So a repository named in ~/.claude/config/test_limits.toml has a most ([<folder that holds .git>] tests = N, lines =
M): once it is reached, a commit that adds tests, or lines of test files, takes out as many. A commit that takes out
more than it adds always passes. No file, or no entry: only the reason is asked. TEST_LIMITS_SETTINGS names another
file (the self-test's).

Fix recurrence (owner, 2026-11-29: "No point finding a problem doing a temporary fix which recurs again"; "Is there a
gap in our process?"): a commit whose subject is a fix (`fix:`, `fix(scope):`, `fix!:`, or a plain `Fix`/`Fixes`/
`Fixed`) must carry a `Recurrence:` line of at least three words: what was searched for the same failure, what earlier
occurrences it found (or none), and the shared cause the commit removes. A cluster home quota failed jobs three
times (15 Nov, 29 Nov twice) because each fix patched that day's job only.

One batch (owner, 2026-12-20: "when you find a problem, fix it, fix all the problem once, then run the test, so that we
don't just go into this doom loop"; "Is there a flaw in our process? Is this project wide? Fix it if it is"): the same
commit must carry a `Left:` line, the known faults of the same job it does not mend, each with its reason, or `none
known`. That day a speed fault was mended, the training restarted, 5% gained: 15 faults of the same kind were in the
step and one had been mended. Both commits were typed `perf`, which no check read; a `perf` subject counts as a fix now.
The subject is read from the first
-m/--message value, a -F/--file message file, or a `-F -` heredoc; a commit that gives none on its command line
(editor, -C/-c reuse, --no-edit, --fixup) is not checked, and logged so.

Fail-open on anything unexpected. Escape hatches (log only): CCLAUDE_TEST_GROWTH_MODE=observe,
CCLAUDE_RECURRENCE_MODE=observe.
Log: $CLAUDE_CONFIG_DIR/test_growth_check.log, every decision, with the file set it counted over and the recurrence
verdict.
"""

from __future__ import annotations

import json
import os
import re
import fnmatch
import shlex
import subprocess
import sys
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path

COMMIT = re.compile(r"(^|[;&|`(])\s*git\b[^;&|]*\scommit(\s|$)")
TESTS_LINE = re.compile(r"(^|[\s\"'])Tests:\s*\S")
# A fix subject: conventional `fix` or `perf` (a speed fault mended), with a scope or `!`, or a plain leading
# Fix/Fixes/Fixed (fixup!/Revert are not).
FIX_SUBJECT = re.compile(r"^((fix|perf)(\([^)]*\))?!?:|fix(es|ed)?\b(?!!))", re.I)
# The recurrence paragraph: `Recurrence:` and at least three words (what was searched, what it found).
RECURRENCE_LINE = re.compile(r"(^|[\s\"'])Recurrence:[ \t]*\S+([ \t]+\S+){2,}")
# What the fix leaves unmended: `Left:` and at least two words (`none known`, or each known fault with its reason).
LEFT_LINE = re.compile(r"(^|[\s\"'])Left:[ \t]*\S+[ \t]+\S+")
COUNTERS: list[tuple[re.Pattern[str], re.Pattern[str]]] = [
    (re.compile(r"(^|/)(test_[^/]*|[^/]*_test)\.py$|(^|/)tests?/[^/]*\.py$"), re.compile(r"^\s*(async\s+)?def test_", re.M)),
    (re.compile(r"_test\.go$"), re.compile(r"^func Test", re.M)),
    (re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$"), re.compile(r"^\s*(it|test)(\.each\([^)]*\))?\(", re.M)),
    (re.compile(r"\.bats$"), re.compile(r"^@test ", re.M)),
    # pgTAP: one check a line, `select [schema.]is(...)`; its own function names (pgtap.org documentation)
    (
        re.compile(r"\.test\.sql$"),
        re.compile(
            r"^\s*select\s+(?:\w+\.)?(?:is|isnt|ok|matches|cmp_ok|(?:results|set|bag)_(?:eq|ne|has|hasnt)|(?:throws|lives|performs)_\w+|"
            r"is_empty|isnt_empty|row_eq|(?:has|hasnt|col|check|isnt|is)_\w+|policies_are)\s*\(",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
]


class FileSource(StrEnum):
    """Which set of files a decision counted over (logged)."""

    WHOLE_TREE = "whole-tree"
    PATHSPEC = "pathspec"
    ALL = "all"
    INDEX = "index"


@dataclass(frozen=True)
class FileSet:
    """The test files a commit will include; `worktree` are read from the working tree, the rest from the index."""

    sources: frozenset[FileSource]
    files: tuple[str, ...]
    worktree: frozenset[str]


@dataclass(frozen=True)
class Growth:
    total: int
    grown: list[str]
    left_out: int  # untracked test files the command does not add
    sources: str
    lines: int = 0
    root: Path | None = None
    base: str = ""


@dataclass(frozen=True)
class Size:
    """How many tests a repository holds, or may hold, and how many lines of test files."""

    tests: int
    lines: int


@dataclass(frozen=True)
class CommitArgs:
    all: bool
    include: bool
    pathspecs: tuple[str, ...]


def git(repo: Path, *args: str) -> str | None:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    return done.stdout if done.returncode == 0 else None


def names(repo: Path, *args: str) -> list[str]:
    """Paths printed by a `git <listing> ...` run NUL-separated (`-z` goes before any `--`)."""
    return [p for p in (git(repo, args[0], "-z", *args[1:]) or "").split("\0") if p]


def is_test_file(path: str) -> bool:
    return any(name.search(path) for name, _ in COUNTERS)


def count(path: str, text: str | None) -> int:
    if not text:
        return 0
    return next((len(fn.findall(text)) for name, fn in COUNTERS if name.search(path)), 0)


def repo_of(cmd: str, cwd: str) -> Path:
    """The directory the commit runs in: `git -C <dir>`, else a leading `cd <dir> &&`, else the session's."""
    try:
        words = shlex.split(cmd, posix=True)
    except ValueError:
        words = cmd.split()
    base = Path(cwd)
    if words[:1] == ["cd"] and len(words) > 1:
        base = base / Path(words[1]).expanduser()
    for i, word in enumerate(words[:-1]):
        if word == "git" and words[i + 1] == "-C" and i + 2 < len(words):
            return base / Path(words[i + 2]).expanduser()
    return base


def message(cmd: str, repo: Path) -> str:
    """The command (holds -m and heredoc text) plus a named -F/--file message file."""
    found = re.search(r"(?:-F|--file=?)\s*([^\s;&|]+)", cmd)
    if found and found.group(1) != "-":
        path = Path(found.group(1)).expanduser()
        path = path if path.is_absolute() else repo / path
        try:
            return cmd + "\n" + path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass
    return cmd


GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
ADD_ALL = {"-A", "--all"}
ADD_TRACKED = {"-u", "--update"}
ENV_ASSIGNMENT = re.compile(r"^\w+=")
# A heredoc body (kept out of tokenising: a quote in its text would make the whole command unparseable).
HEREDOC = re.compile(r"(<<-?[ \t]*(['\"]?)(\w+)\2[^\n]*\n).*?^[ \t]*\3[ \t]*$\n?", re.M | re.S)
# The word that stands for a heredoc's body while the command is split (ours; no real command holds it).
BODY_WORD = "HEREDOC_BODY_"
BODY_REF = re.compile(BODY_WORD + r"(\d+)")
# Facts from `git commit -h`: the options that take a separate value, and the short ones whose value may be attached.
COMMIT_SHORT_VALUE = set("mFcCt")
COMMIT_SHORT_OPTIONAL = set("Su")
COMMIT_LONG_VALUE = {"--message", "--file", "--reuse-message", "--reedit-message", "--author", "--date", "--fixup",
                     "--squash", "--trailer", "--template", "--cleanup"}


@dataclass(frozen=True)
class CommitMessage:
    """One commit's first line, and every word and heredoc that belongs to it."""

    subject: str
    text: str


def segments(cmd: str) -> list[list[str]] | None:
    """The command split at `;`, `&&`, `||`, `|`, `&`, parentheses and line breaks outside quotes, without
    redirections; None when it cannot be parsed."""
    try:
        joined = HEREDOC.sub(r"\1", cmd).replace("\\\n", " ")  # a line carried on with a backslash is one line
        lexer = shlex.shlex(joined, posix=True, punctuation_chars="();<>|&\n")
        lexer.whitespace = " \t\r"
        lexer.whitespace_split = True
        words = list(lexer)
    except ValueError:
        return None
    out: list[list[str]] = []
    segment: list[str] = []
    skip = False
    for word in [*words, ";"]:
        chars = set(word)
        if skip:
            skip = False
        elif word and chars <= set("<>&|") and chars & set("<>"):  # a redirection: drop it, its target and a `2` before it
            if segment[-1:] and segment[-1].isdigit():
                segment.pop()
            skip = True
        elif word and chars <= set("&|;()\n"):
            if segment:
                out.append(segment)
            segment = []
        else:
            segment.append(word)
    return out


def git_args(segment: list[str], verb: str) -> list[str] | None:
    """The words after `git [global options] <verb>` when the segment is that git command, else None."""
    i = 0
    while i < len(segment) and ENV_ASSIGNMENT.match(segment[i]):
        i += 1
    if segment[i:i + 1] != ["git"]:
        return None
    i += 1
    while i < len(segment) and segment[i].startswith("-"):
        i += 2 if segment[i] in GIT_OPTS_WITH_VALUE else 1
    return segment[i + 1:] if segment[i:i + 1] == [verb] else None


def add_pathspecs(cmd: str) -> list[str] | None:
    """Pathspecs of every `git add` in the command (`ADD_ALL`/`ADD_TRACKED` markers for -A/--all, -u/--update);
    None when the command cannot be parsed."""
    parsed = segments(cmd)
    if parsed is None:
        return None
    specs: list[str] = []
    for segment in parsed:
        args = git_args(segment, "add")
        if args is not None:
            cut = args.index("--") if "--" in args else len(args)
            specs += [a for a in args[:cut] if a in ADD_ALL | ADD_TRACKED or not a.startswith("-")] + args[cut + 1:]
    return specs


def parse_commit(args: list[str]) -> CommitArgs | None:
    """-a/-i flags and pathspecs of one `git commit`, skipping option values; None when they cannot be read."""
    every = include = False
    specs: list[str] = []
    i = 0
    while i < len(args):
        arg = args[i]
        i += 1
        if arg == "--":
            specs += args[i:]
            break
        if arg.startswith("--"):
            name, equals, _ = arg.partition("=")
            if name == "--pathspec-from-file":
                return None
            i += 1 if name in COMMIT_LONG_VALUE and not equals else 0
            every |= name == "--all"
            include |= name == "--include"
        elif arg.startswith("-") and arg != "-":
            for pos, flag in enumerate(arg[1:], 1):
                if flag in COMMIT_SHORT_VALUE:
                    i += 1 if pos == len(arg) - 1 else 0
                    break
                if flag in COMMIT_SHORT_OPTIONAL:
                    break
                every |= flag == "a"
                include |= flag == "i"
        else:
            specs.append(arg)
    if any(spec.startswith(":") for spec in specs):  # pathspec magic is not matched here
        return None
    return CommitArgs(every, include, tuple(specs))


def commit_invocations(cmd: str) -> list[CommitArgs] | None:
    """Every `git commit` in the command; None when the command cannot be parsed or holds none."""
    parsed = segments(cmd)
    if parsed is None:
        return None
    found: list[CommitArgs] = []
    for segment in parsed:
        args = git_args(segment, "commit")
        if args is not None:
            one = parse_commit(args)
            if one is None:
                return None
            found.append(one)
    return found or None


def matching(files: list[str], specs: list[str], repo: Path, root: Path) -> list[str]:
    """The files a list of pathspecs (relative to `repo`) selects: exact path, directory prefix, glob or `.`."""
    rels = [os.path.relpath((repo / spec).resolve(), root.resolve()) for spec in specs]
    return [path for path in files
            if any(rel == "." or path == rel or path.startswith(rel + "/") or fnmatch.fnmatch(path, rel) for rel in rels)]


def added_files(files: list[str], cmd: str, repo: Path, root: Path, untracked: bool) -> list[str]:
    """The files the command's own `git add` takes in (all of them when the command cannot be parsed)."""
    specs = add_pathspecs(cmd)
    if specs is None or ADD_ALL & set(specs) or (not untracked and ADD_TRACKED & set(specs)):
        return files
    return matching(files, [spec for spec in specs if spec not in ADD_TRACKED], repo, root)


def select(root: Path, repo: Path, base: str, cmd: str, amend: bool, wanted: Callable[[str], bool] = is_test_file) -> tuple[FileSet, int]:
    """The files of the kind `wanted` (test files) the commit will include and how each is read, and the untracked ones left out."""
    tracked = [p for p in names(root, "diff", "--name-only", base, "--") if wanted(p)]
    staged = [p for p in names(root, "diff", "--cached", "--name-only", base, "--") if wanted(p)]
    untracked = [p for p in names(root, "ls-files", "--others", "--exclude-standard") if wanted(p)]
    new = added_files(untracked, cmd, repo, root, untracked=True)
    invocations = commit_invocations(cmd)
    if invocations is None:
        everything = tracked + new
        whole = FileSet(frozenset({FileSource.WHOLE_TREE}), tuple(dict.fromkeys(everything)), frozenset(everything))
        return whole, len(untracked) - len(new)
    in_head = [p for p in names(root, "diff", "--name-only", "HEAD^", "HEAD", "--") if wanted(p)] if amend else []
    files: list[str] = []
    worktree: list[str] = []
    sources: set[FileSource] = set()
    for one in invocations:
        if one.pathspecs:
            sources.add(FileSource.PATHSPEC)
            picked = matching(tracked + new, list(one.pathspecs), repo, root)
            files += picked + in_head + (staged if one.include else [])
            worktree += picked
        elif one.all:
            sources.add(FileSource.ALL)
            files += tracked + new
            worktree += tracked + new
        else:
            sources.add(FileSource.INDEX)
            taken = added_files(tracked, cmd, repo, root, untracked=False) + new
            files += staged + taken
            worktree += taken
    return FileSet(frozenset(sources), tuple(dict.fromkeys(files)), frozenset(worktree)), len(untracked) - len(new)


def growth(repo: Path, amend: bool, cmd: str = "") -> Growth:
    """Tests added over the commit being built on, in the files the commit will include."""
    top = (git(repo, "rev-parse", "--show-toplevel") or "").strip()
    if not top:
        return Growth(0, [], 0, "no-repo")
    root = Path(top)
    base = "HEAD^" if amend else "HEAD"
    if git(root, "rev-parse", "--verify", "-q", base) is None:
        base = (git(root, "hash-object", "-t", "tree", "/dev/null") or "").strip()
    chosen, left_out = select(root, repo, base, cmd, amend)
    total, lines, grown = 0, 0, []
    for path in chosen.files:
        if path in chosen.worktree:
            file = root / path
            text = file.read_text(encoding="utf-8", errors="replace") if file.is_file() else None
        else:
            text = git(root, "show", f":{path}")
        before = git(root, "show", f"{base}:{path}")
        delta = count(path, text) - count(path, before)
        total += delta
        lines += (text or "").count("\n") - (before or "").count("\n")
        if delta > 0:
            grown.append(f"{path} +{delta}")
    source = "merge" if merging(root) else "+".join(sorted(chosen.sources))
    return Growth(total, grown, left_out, source, lines, root, base)


def merging(root: Path) -> bool:
    """A merge under way, in a main clone or a worktree (whose .git is a file)."""
    at = (git(root, "rev-parse", "--path-format=absolute", "--git-path", "MERGE_HEAD") or "").strip()
    return bool(at) and Path(at).exists()


def limit_of(root: Path) -> tuple[str, Size] | None:
    """The repository's name (the folder that holds its .git, so a worktree has its repository's) and its limit."""
    settings = Path(os.environ.get("TEST_LIMITS_SETTINGS") or Path.home() / ".claude/config/test_limits.toml")
    if not settings.is_file():
        return None
    shared = (git(root, "rev-parse", "--path-format=absolute", "--git-common-dir") or "").strip()
    name = Path(shared).parent.name
    stated = tomllib.loads(settings.read_text(encoding="utf-8")).get(name)
    return (name, Size(stated["tests"], stated["lines"])) if stated else None


def held(root: Path, base: str) -> Size:
    """What the repository holds at `base`, over all its test files."""
    listed = [line.split("\t", 1) for line in (git(root, "ls-tree", "-r", "-z", base) or "").split("\0") if line]
    files = [(path, meta.split()[2]) for meta, path in listed if is_test_file(path) and meta.split()[1] == "blob"]
    asked = "".join(f"{blob}\n" for _, blob in files).encode()
    out = subprocess.run(["git", "-C", str(root), "cat-file", "--batch"], input=asked, capture_output=True, check=True).stdout
    tests = lines = at = 0
    for path, _ in files:
        head_end = out.index(b"\n", at)
        size = int(out[at:head_end].split()[2])
        text = out[head_end + 1:head_end + 1 + size].decode("utf-8", errors="replace")
        at = head_end + 1 + size + 1
        tests += count(path, text)
        lines += text.count("\n")
    return Size(tests, lines)


def over_the_limit(found: Growth) -> tuple[str, str]:
    """What the log says of the limit, and the refusal when the commit goes on past it (else empty)."""
    limit = limit_of(found.root) if found.root else None
    if found.root is None or limit is None:
        return "none", ""
    name, most = limit
    if found.total <= 0 and found.lines <= 0:
        return "not-grown", ""
    now = held(found.root, found.base)
    after = Size(now.tests + found.total, now.lines + found.lines)
    said = f"{after.tests}/{most.tests}tests,{after.lines}/{most.lines}lines"
    over = []
    if found.total > 0 and after.tests > most.tests:
        over.append(f"at least {min(found.total, after.tests - most.tests)} test(s)")
    if found.lines > 0 and after.lines > most.lines:
        over.append(f"at least {min(found.lines, after.lines - most.lines)} line(s) of tests")
    if not over:
        return said, ""
    return said, (
        f"TOO MANY TESTS: {name} would hold {after.tests} tests in {after.lines} lines; its limit is {most.tests} in\n"
        f"{most.lines} (~/.claude/rules/coding-standards.md, 7. Tests). This commit adds {found.total} test(s) and {found.lines} line(s)"
        f"{' (' + '; '.join(found.grown[:6]) + ')' if found.grown else ''}.\n"
        f"A new test replaces an old one: take out {' and '.join(over)} in this same commit. First candidates: the test\n"
        "that should have caught this fault (change it, add none), tests of the same behaviour in the same file, tests\n"
        "that cannot fail, tests of a study that is finished. If the limit itself is wrong here, say why and ask the owner.\n"
    )


def message_option(args: list[str]) -> tuple[str, str] | None:
    """The first message a `git commit`'s words give: ("m", text) for -m/--message, ("F", path) for -F/--file."""
    i = 0
    while i < len(args):
        arg = args[i]
        i += 1
        if arg == "--":
            return None
        for flag, kind in (("--message", "m"), ("--file", "F")):
            if arg == flag and i < len(args):
                return kind, args[i]
            if arg.startswith(flag + "="):
                return kind, arg.partition("=")[2]
        if arg.startswith("-") and not arg.startswith("--") and len(arg) > 1:
            for pos, flag in enumerate(arg[1:], 1):
                if flag in "mF":
                    rest = arg[pos + 1:]
                    if rest:
                        return ("m" if flag == "m" else "F"), rest
                    return (("m" if flag == "m" else "F"), args[i]) if i < len(args) else None
                if flag in COMMIT_SHORT_VALUE:
                    i += 1 if pos == len(arg) - 1 else 0
                    break
    return None


def commit_messages(cmd: str, repo: Path) -> list[CommitMessage]:
    """What each `git commit` of the command says, where the command line gives it."""
    bodies: list[str] = []

    def numbered(heredoc: re.Match[str]) -> str:
        """The heredoc's first line with a word that names its body, so each command keeps its own."""
        bodies.append(heredoc.group(0).split("\n", 1)[1])
        return heredoc.group(1).rstrip("\n") + f" {BODY_WORD}{len(bodies) - 1}\n"

    out = []
    for segment in segments(HEREDOC.sub(numbered, cmd)) or []:
        args = git_args(segment, "commit")
        found = None if args is None else message_option(args)
        if found is None:
            continue
        kind, value = found
        own = [bodies[int(n)] for n in BODY_REF.findall(" ".join(segment)) if int(n) < len(bodies)]
        # `-F -` reads a heredoc; `-m "$(cat <<'EOF' ...)"` holds one (its body is cut out before tokenising).
        if (kind == "F" and value == "-") or (kind == "m" and "<<" in value):
            value = own[0] if own else ""
        elif kind == "F":
            path = Path(value).expanduser()
            try:
                value = (path if path.is_absolute() else repo / path).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
        lines = [line for line in value.splitlines() if line.strip() and not line.lstrip().startswith("#")]
        if lines:
            out.append(CommitMessage(lines[0].strip(), "\n".join([*segment, *own, value])))
    return out


def unsaid(text: str) -> list[str]:
    """The lines a fix's message lacks."""
    asked = (("Recurrence:", RECURRENCE_LINE), ("Left:", LEFT_LINE))
    return [name for name, line in asked if not line.search(text)]


def recurrence_verdict(found: list[CommitMessage]) -> tuple[str, list[str]]:
    """`n/a` (not a fix, or no subject on the command line), `ALLOW` (says both) or the mode (BLOCK/OBSERVE), and the lines
    that a fix among the commits lacks."""
    if not found:
        return "n/a-no-subject", []
    fixes = [commit for commit in found if FIX_SUBJECT.match(commit.subject)]
    if not fixes:
        return "n/a", []
    lacks = sorted({name for commit in fixes for name in unsaid(commit.text)}, reverse=True)
    return (os.environ.get("CCLAUDE_RECURRENCE_MODE", "BLOCK").upper() if lacks else "ALLOW"), lacks


def main() -> int:
    data = json.loads(sys.stdin.read() or "{}")
    cmd = (data.get("tool_input") or {}).get("command") or ""
    if not COMMIT.search(cmd):
        return 0
    repo = repo_of(cmd, data.get("cwd") or os.getcwd())
    found = growth(repo, amend="--amend" in cmd, cmd=cmd)
    text = message(cmd, repo)
    justified = found.sources == "merge" or bool(TESTS_LINE.search(text))  # a merge: said on its branch; only the limit holds
    verdict = "ALLOW" if found.total <= 0 or justified else os.environ.get("CCLAUDE_TEST_GROWTH_MODE", "BLOCK").upper()
    limit, refusal = over_the_limit(found)
    if refusal:
        verdict = os.environ.get("CCLAUDE_TEST_GROWTH_MODE", "BLOCK").upper()
    recurrence, lacks = recurrence_verdict(commit_messages(cmd, repo))
    log = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "test_growth_check.log"
    with log.open("a", encoding="utf-8") as out:
        out.write(f"{datetime.now().isoformat(timespec='seconds')} {verdict} repo={repo} tests={found.total:+d} "
                  f"lines={found.lines:+d} limit={limit} untracked_test_files_not_added={found.left_out} files={found.sources}"
                  f"{'' if recurrence in ('ALLOW', 'n/a', 'n/a-no-subject') else ' lacks=' + ','.join(lacks)}"
                  f" recurrence={recurrence}\n")
    if verdict == "BLOCK" and refusal:
        sys.stderr.write(refusal)
    elif verdict == "BLOCK":
        sys.stderr.write(
            f"TEST GROWTH: this commit adds {found.total} test(s) ({'; '.join(found.grown[:6])}) and its message does not say why.\n"
            "Owner rule (~/.claude/rules/coding-standards.md, 7. Tests): first fold each new check into an existing\n"
            "test of the same behaviour, and delete any new test that only repeats one. If tests still grow, add a line\n"
            "to the message: `Tests: +N, <the defect each new test catches that no existing test does>`.\n"
        )
    if recurrence == "BLOCK" and "Recurrence:" in lacks:
        sys.stderr.write(
            "FIX RECURRENCE: this commit mends a fault (fix or perf) and its message has no `Recurrence:` line.\n"
            "Owner rule (~/.claude/CLAUDE.md, Fix discipline, item 9): before choosing a fix, search for earlier\n"
            "occurrences of the same failure (CHANGELOG, DECISIONS, `git log --grep`, the error text). If it happened\n"
            "before, the fix goes at the cause the occurrences share, for everything that cause reaches, not only the\n"
            "failing case. Then add to the message: `Recurrence: searched <where> for <the failure>: <earlier\n"
            "occurrences, or none>; <the shared cause this commit removes>`.\n"
        )
    if recurrence == "BLOCK" and "Left:" in lacks:
        sys.stderr.write(
            "ONE BATCH: this commit mends a fault (fix or perf) and its message has no `Left:` line.\n"
            "Owner rule (~/.claude/CLAUDE.md, 'Fix in one batch, test once'): list every known fault of the same job\n"
            "and of the same kind, mend all that change no result in this commit, then test once. Then add to the\n"
            "message: `Left: <each known fault not mended here>: <why>`, or `Left: none known, searched <where>`.\n"
        )
    return 2 if "BLOCK" in (verdict, recurrence) else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # noqa: BLE001 - fail open: a broken check must never block a commit
        sys.exit(0)
