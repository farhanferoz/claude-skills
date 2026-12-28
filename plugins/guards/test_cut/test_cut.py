"""Cut a project's tests by what each one reaches: test_cut.py PROJECT STEP [ARGS]

    measure [WORKTREE]        one coverage pass with a context per test (into <out>/before, or <out>/after)
    table                     every test's verdict, and the table of totals that needs the owner's yes
    parts                     the repeats in reading parts, and the decision file of the finished work
    cut WORKTREE [PART...]    apply complete decision files in a linked worktree
    compare                   branches of live code that the kept tests no longer reach

PROJECT names a [projects.<name>] block of ~/.claude/config/test_cut.toml (or of the file in $TEST_CUT_SETTINGS);
projects.example.toml beside this file shows one.
The tool needs the standard library only; the project's Python needs pytest and pytest-cov. See README.md.
"""

from __future__ import annotations

import ast
import csv
import difflib
import heapq
import json
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, fields
from enum import StrEnum
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hooks"))
from test_growth_check import count, held  # noqa: E402  the guard's own count, so the new limit matches what it counts

ASKED = re.compile(r"^--- (?:REPEAT|NEAR-REPEAT|FINISHED) (\S+)", re.M)
NEXT = "Nothing is deleted yet. The owner's yes to this table comes before `parts` and `cut`."
DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


class Verdict(StrEnum):
    PUBLIC = "public"
    FINISHED = "finished work"
    REPEAT = "repeat"
    NEAR = "near repeat"
    NEEDED = "needed"
    UNSEEN = "no line seen"


class Decision(StrEnum):
    KEEP = "keep"
    DELETE = "delete"
    FOLD = "fold"  # written fold:<test that takes its lines>; the test stays until that is done by hand


class Refused(Exception):
    """A step that must not go on; the message names what to do."""


# --------------------------------------------------------------------------------------------------- settings


@dataclass(frozen=True)
class Finished:
    """Finished work named by hand: patterns over test ids or files (tests/a/*, tests/b/test_c.py::*old*)."""

    why: str
    tests: tuple[str, ...]


@dataclass(frozen=True)
class Settings:
    repo: Path
    out: Path
    source: tuple[str, ...]  # folders of the code that is measured and judged
    entries: tuple[str, ...]  # live programs: modules, files or folders
    tests: tuple[str, ...] = ("tests",)
    import_roots: tuple[str, ...] = ("src", ".")  # folders where import names start
    also_search: tuple[str, ...] = ()  # further users, inside git or not (notes, other projects)
    skip: tuple[str, ...] = (".git", "__pycache__", ".venv", "node_modules", "outputs", "wandb")
    search_suffixes: tuple[str, ...] = (".py", ".sh", ".yaml", ".yml", ".toml", ".slurm", ".sbatch", ".service")
    python: tuple[str, ...] = (".venv/bin/python",)
    ruff: tuple[str, ...] = ("ruff",)
    format: tuple[str, ...] = ()  # the project's own formatter for the files the cut touched; default `<ruff> format -q`
    pytest_args: tuple[str, ...] = ()
    env: dict[str, str] = field(default_factory=dict)  # {root} stands for the checkout being measured
    public: str = ""  # a git ref holding another repository's tests
    near: int = 2  # a test adding at most this many branches is a near repeat
    keep_share: float = 0.25  # share of the repeats a reader is expected to keep
    readers: int = 6
    jobs: int = 4
    piece_seconds: float = 100
    piece_timeout: float = 600
    piece_tests: int = 400  # keeps a piece's command line under the system's limit
    rounds: int = 3  # passes over the tests that left no record: a stopped piece is split and run again
    program_bytes: int = 2_000_000  # a larger file among the users is stored data, not a program
    finished: tuple[Finished, ...] = ()
    areas: dict[str, list[str]] = field(default_factory=dict)  # row of the table -> test folders

    @classmethod
    def load(cls, path: Path, project: str) -> Settings:
        blocks = tomllib.loads(path.read_text()).get("projects", {})
        if project not in blocks:
            msg = f"no [projects.{project}] in {path} (it has {sorted(blocks) or 'none'}): add the block"
            raise Refused(msg)
        raw = blocks[project]
        if unknown := set(raw) - {f.name for f in fields(cls)}:
            msg = f"[projects.{project}] has unknown settings {sorted(unknown)}: correct or remove them"
            raise Refused(msg)
        if missing := {"repo", "source", "entries", "out"} - set(raw):
            msg = f"[projects.{project}] in {path} lacks {sorted(missing)}: add them"
            raise Refused(msg)
        values = {k: tuple(v) if isinstance(v, list) else v for k, v in raw.items()}
        here = path.resolve().parent
        values["repo"] = (here / Path(raw["repo"]).expanduser()).resolve()
        values["out"] = (here / Path(raw["out"]).expanduser()).resolve()
        values["finished"] = tuple(Finished(g["why"], tuple(g["tests"])) for g in raw.get("finished", []))
        return cls(**values)

    def command(self, command: tuple[str, ...]) -> list[str]:
        """The command with its program found from the repository (a worktree has no environment of its own)."""
        first = Path(command[0]).expanduser()
        if len(first.parts) > 1:
            first = self.repo / first
        return [str(first), *(str(Path(a).expanduser()) if a.startswith("~") else a for a in command[1:])]

    def environment(self, root: Path) -> dict[str, str]:
        # COVERAGE_CORE: the default core of Python 3.14 cannot tell tests apart and records a line for the first
        # test that reaches it only, so a repeat would look unmeasured.
        base = {"CUDA_VISIBLE_DEVICES": "", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "COVERAGE_CORE": "ctrace"}
        own = {k: v.replace("{root}", str(root)) for k, v in self.env.items()}
        return {**os.environ, **base, **own, "PYTHONDONTWRITEBYTECODE": "1"}


def git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)
    if done.returncode:
        msg = f"git {' '.join(args)} in {root}: {done.stderr.strip()}"
        raise Refused(msg)
    return done.stdout


def tracked(root: Path, folders: tuple[str, ...]) -> list[str]:
    return [p for p in git(root, "ls-files", "-z", "--", *folders).split("\0") if p.endswith(".py")]


def is_test_file(path: str) -> bool:
    name = Path(path).name
    return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))


def test_files(s: Settings, root: Path) -> list[str]:
    return [p for p in tracked(root, s.tests) if is_test_file(p) and (root / p).is_file()]


def functions(file: str, source: str) -> Iterator[tuple[str, ast.stmt]]:
    """Every test function of a file as (id, node), classes included."""

    def walk(body: list[ast.stmt], prefix: tuple[str, ...]) -> Iterator[tuple[str, ast.stmt]]:
        for node in body:
            if isinstance(node, ast.ClassDef):
                yield from walk(node.body, (*prefix, node.name))
            elif isinstance(node, DEFS) and node.name.startswith("test_"):
                yield "::".join((file, *prefix, node.name)), node

    yield from walk(ast.parse(source).body, ())


# --------------------------------------------------------------------------------------------- what is live


class Code:
    """The source files, what each imports, and which of them a live program reaches."""

    def __init__(self, s: Settings, root: Path) -> None:
        self.s, self.root = s, root
        self.files = [p for p in tracked(root, s.source) if not self._is_test(p)]
        self.names: dict[str, set[str]] = defaultdict(set)  # import name or path without .py -> files
        for f in self.files:
            stem = f[:-3].removesuffix("/__init__")
            self.names[stem].add(f)
            for base in s.import_roots:
                prefix = "" if base == "." else f"{base.rstrip('/')}/"
                if stem.startswith(prefix):
                    self.names[stem[len(prefix) :].replace("/", ".")].add(f)
        self.tops = {n.split(".")[0] for n in self.names if "/" not in n}
        # A top package is imported by everything and says nothing about use.
        self.tops_packages = {f for n, fs in self.names.items() if "." not in n for f in fs if f.endswith("__init__.py")}
        self.deps = {f: self.uses(root / f, f) - {f} for f in self.files}

    def _is_test(self, path: str) -> bool:
        return any(path == t or path.startswith(f"{t.rstrip('/')}/") for t in self.s.tests)

    def resolve(self, name: str, sep: str = ".") -> set[str]:
        """The files of a name, or of the longest part of it that is one."""
        while name and name not in self.names:
            name = name.rpartition(sep)[0]
        return self.names.get(name, set()) - self.tops_packages

    def uses(self, path: Path, rel: str = "") -> set[str]:
        """The source files a program or config names: imports, dotted names, and file names."""
        text = path.read_text(errors="replace")
        found: set[str] = set()
        dotted = re.compile(rf"\b(?:{'|'.join(map(re.escape, self.tops)) or '$^'})(?:\.\w+)+")
        if path.suffix == ".py":
            try:
                tree = ast.parse(text)
            except SyntaxError:
                tree = ast.Module(body=[], type_ignores=[])
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found.update(*(self.resolve(a.name) for a in node.names))
                elif isinstance(node, ast.ImportFrom):
                    module, sep = node.module or "", "."
                    if node.level and rel:
                        base = Path(rel).parents[node.level - 1]
                        module, sep = (base / module.replace(".", "/")).as_posix(), "/"
                    found |= self.resolve(module, sep)
                    found.update(*(self.resolve(f"{module}{sep}{a.name}", sep) for a in node.names))
                elif isinstance(node, ast.Constant) and isinstance(node.value, str) and dotted.fullmatch(node.value.strip()):
                    found |= self.resolve(node.value.strip())
        if not rel:  # a user outside the source: every mention counts, on the side of keeping
            found.update(*(self.resolve(m) for m in dotted.findall(text)))
            for module, imported in re.findall(r"from\s+([\w.]+)\s+import\s+(\([^)]*\)|[^\n]*)", text):
                found.update(*(self.resolve(f"{module}.{a}") for a in re.findall(r"\w+", imported)))
            for mention in set(re.findall(r"[\w./-]*\w\.py\b", text)):
                tail = mention.lstrip("./")
                found.update(f for f in self.files if f == tail or f.endswith(f"/{tail}"))
        return found

    def live(self) -> set[str]:
        roots: set[str] = set()
        for entry in (*self.s.entries, *self.s.also_search):
            path = self.root / Path(entry).expanduser()
            if not path.exists():
                if not (named := self.names.get(entry)):
                    msg = f"entry or folder {entry!r} is neither a path nor a module: what it uses would look dead"
                    raise Refused(msg)
                roots |= named
                continue
            for program in self._programs(path):
                inside = program.relative_to(self.root).as_posix() if program.is_relative_to(self.root) else ""
                if inside in self.deps:
                    roots.add(inside)
                else:
                    roots |= self.uses(program)
        return self.closure(roots)

    def run_by_hand(self) -> set[str]:
        """Modules with a command line of their own: no importer by design, so their use cannot be seen."""
        guard = re.compile(r"^if __name__ == [\"']__main__[\"']:", re.M)  # Python's own mark of a program
        return {f for f in self.files if guard.search((self.root / f).read_text())}

    def closure(self, roots: set[str]) -> set[str]:
        """The roots and everything they import, directly or through another module."""
        roots, seen = set(roots), set()
        while roots:
            f = roots.pop()
            if f not in seen:
                seen.add(f)
                roots |= self.deps.get(f, set())
        return seen

    def _programs(self, path: Path) -> Iterator[Path]:
        if path.is_file():
            yield path
            return
        for folder, subfolders, names in os.walk(path):
            here = Path(folder)
            subfolders[:] = [
                d
                for d in subfolders
                if d not in self.s.skip and not any(here / d == self.root / t for t in self.s.tests)
            ]
            for name in names:
                p = here / name
                if p.suffix in self.s.search_suffixes and p.is_file() and p.stat().st_size <= self.s.program_bytes:
                    yield p


# ------------------------------------------------------------------------------------------------- measure


def junit_key(test_id: str) -> tuple[str, str]:
    head, _, case = test_id.partition("[")
    file, *names = head.split("::")
    return ".".join([file[:-3].replace("/", "."), *names[:-1]]), names[-1] + (f"[{case}" if case else "")


def junit(folder: Path) -> dict[tuple[str, str], tuple[float, str]]:
    """(class, name) -> (seconds, passed | skipped | failure | error) over a pass's reports."""
    out = {}
    for report in sorted(folder.glob("j_*.xml")):
        try:
            tree = ET.parse(report)
        except ET.ParseError:
            continue  # a piece stopped while writing: its tests have no record and run again
        for case in tree.iter("testcase"):
            outcome = next((k for k in ("failure", "error", "skipped") if case.find(k) is not None), "passed")
            out[case.get("classname"), case.get("name")] = float(case.get("time") or 0), outcome
    return out


def by_function(report: dict[tuple[str, str], tuple[float, str]]) -> dict[tuple[str, str], tuple[float, set[str]]]:
    """The cases of a parametrised test added up: seconds, and the outcomes seen."""
    out: dict[tuple[str, str], tuple[float, set[str]]] = {}
    for (classname, name), (seconds, outcome) in report.items():
        key = classname, name.split("[")[0]
        total, seen = out.get(key, (0.0, set()))
        out[key] = total + seconds, seen | {outcome}
    return out


def conftest_folder(root: Path, file: str) -> str:
    """The nearest folder above a test file with a conftest.py."""
    return next((d.as_posix() for d in Path(file).parents if (root / d / "conftest.py").is_file()), "")


def cut_pieces(root: Path, ids: list[str], seconds: dict[tuple[str, str], float], limit: float,
               most: int) -> list[list[str]]:  # fmt: skip
    """Pieces of about `limit` seconds and `most` tests; a file stays together where it can, for its shared fixtures.

    Two folders that each have a conftest.py never share a piece: both files are the module `conftest`.
    """
    by_file: dict[str, list[str]] = defaultdict(list)
    for i in ids:
        by_file[i.split("::")[0]].append(i)
    pieces: list[list[str]] = [[]]
    cost, last = 0.0, ""
    for f in sorted(by_file, key=lambda f: conftest_folder(root, f)):  # sorted keeps the files' order in a folder
        apart, last = conftest_folder(root, f) != last, conftest_folder(root, f)
        for i in by_file[f]:
            c = seconds.get(junit_key(i), 1.0) + 0.02  # one second for a test never timed
            if pieces[-1] and (apart or cost + c > limit or len(pieces[-1]) >= most):
                pieces.append([])
                cost = 0.0
            pieces[-1].append(i)
            cost += c
            apart = False
    return pieces


def run_piece(s: Settings, root: Path, folder: Path, number: int, ids: list[str]) -> None:
    # Where pytest itself would put it: tests judge a path by its place (a cache folder) and cut long ones in messages.
    temp, log = Path(tempfile.mkdtemp(prefix="cut")), folder / f"log_{number:03d}.txt"
    settings = folder / f"children_{number:03d}.ini"
    # Read by each child process for itself, so ${PYTEST_CURRENT_TEST-} is the test that started it.
    # Coverage takes a file named as source for a module and imports it once more by itself, which numpy refuses: measure the
    # whole tree then, since the table looks only at the files of `source` anyway.
    folders = s.source if all((root / d).is_dir() for d in s.source) else (".",)
    source = "".join(f"    {root / d}\n" for d in folders)
    settings.write_text(
        f"[run]\nbranch = True\nparallel = True\ndata_file = {folder / f'c.{number:03d}'}\n"
        f"context = ${{PYTEST_CURRENT_TEST-}}\nsource =\n{source}"
    )
    command = [*s.command(s.python), "-m", "pytest", "-q", "-p", "child_processes", "-p", "no:cacheprovider",
               "-o", "addopts=", *s.pytest_args,
               *(f"--cov={d}" for d in folders), "--cov-branch", "--cov-context=test", "--cov-report=",
               f"--basetemp={temp}", f"--junitxml={folder / f'j_{number:03d}.xml'}", *ids]  # fmt: skip
    env = s.environment(root) | {"COVERAGE_FILE": str(folder / f"c.{number:03d}"),
                                 "TEST_CUT_CHILD_SETTINGS": str(settings),
                                 "TEST_CUT_CHILD_LOG": str(folder / f"started_{number:03d}.jsonl")}  # fmt: skip
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [env.get("PYTHONPATH"), str(Path(__file__).resolve().parent)]))
    with log.open("w") as out:
        run = subprocess.Popen(command, cwd=root, env=env, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = str(run.wait(timeout=s.piece_timeout))
        except subprocess.TimeoutExpired:
            os.killpg(run.pid, signal.SIGKILL)
            run.wait()
            code = "stopped at piece_timeout"
    shutil.rmtree(temp, ignore_errors=True)
    tail = log.read_text(errors="replace").strip().split("\n")[-1]
    print(f"piece {number:03d}: {len(ids)} tests, exit {code}: {tail[:150]}", flush=True)


def check_imports_own_code(s: Settings, root: Path, code: Code) -> None:
    """A worktree measured with another checkout's code installed would compare nothing."""
    probe = ("import importlib.util as u,sys\nfor n in sys.argv[1:]:\n s=u.find_spec(n)\n"
             " print(s.origin if s and s.origin else '')")  # fmt: skip
    done = subprocess.run([*s.command(s.python), "-c", probe, *sorted(t for t in code.tops if t.isidentifier())],
                          cwd=root, env=s.environment(root), capture_output=True, text=True, check=False)  # fmt: skip
    if done.returncode:
        msg = f"the project's python does not run:\n{done.stderr[-2000:]}"
        raise Refused(msg)
    own = {Path(f).name for f in code.files}
    for origin in map(Path, filter(None, done.stdout.split("\n"))):
        others = origin.is_file() and not origin.resolve().is_relative_to(root) and origin.name in own
        others = others and "site-packages" not in origin.parts
        if others and s.repo.resolve() != root and origin.resolve().is_relative_to(s.repo):
            msg = f"{origin} would be imported, not the code of {root}: set env PYTHONPATH with {{root}}"
            raise Refused(msg)


def check_coverage(s: Settings, root: Path) -> None:
    """Every piece fails without these; a coverage built for another Python has no compiled tracer."""
    probe = [*s.command(s.python), "-c", "import sys,pytest_cov,coverage.tracer; print(sys.version.split()[0])"]
    done = subprocess.run(probe, cwd=root, env=s.environment(root), capture_output=True, text=True, check=False)
    if done.returncode:
        msg = (f"pytest-cov or coverage's compiled tracer does not load in the project's python:\n{done.stderr[-600:]}\n"
               "Install both for that python into a folder of its own and put it on PYTHONPATH in the project's `env`:\n"
               "  uv pip install --python <the project's python> --target <folder> --no-deps pytest-cov coverage")  # fmt: skip
        raise Refused(msg)


def measure(s: Settings, args: list[str]) -> None:
    root = Path(args[0]).resolve() if args else s.repo
    folder = s.out / ("after" if args else "before")
    code = Code(s, root)
    check_imports_own_code(s, root, code)
    check_coverage(s, root)
    collect = [*s.command(s.python), "-m", "pytest", "--collect-only", "-q", "-o", "addopts=", "-p", "no:cacheprovider",
               *s.pytest_args, *s.tests]  # fmt: skip
    done = subprocess.run(collect, cwd=root, env=s.environment(root), capture_output=True, text=True, check=False)
    ids = [line for line in done.stdout.split("\n") if re.match(r"\S+\.py::", line)]
    if done.returncode or not ids:
        msg = f"collection failed:\n{(done.stdout + done.stderr)[-3000:]}"
        raise Refused(msg)
    if folder.exists():
        if any(folder.iterdir()) and not (folder / "meta.json").is_file():
            msg = f"{folder} holds something that is not a pass of this tool: choose another `out`"
            raise Refused(msg)
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    meta = {"root": str(root), "commit": git(root, "rev-parse", "HEAD").strip(), "finished": False}
    (folder / "meta.json").write_text(json.dumps(meta))
    for f in code.files:  # what was measured, so that `compare` can follow lines and say what changed
        (folder / "src" / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / f, folder / "src" / f)

    seconds = {k: v[0] for k, v in junit(s.out / "before").items()} if args else {}
    left, limit, number = ids, s.piece_seconds, 0
    for _ in range(s.rounds):
        pieces = cut_pieces(root, left, seconds, limit, s.piece_tests)
        print(f"{len(left)} tests in {len(pieces)} pieces, {s.jobs} at once", flush=True)
        with ThreadPoolExecutor(s.jobs) as pool:
            list(pool.map(lambda p: run_piece(s, root, folder, *p), enumerate(pieces, number)))
        number += len(pieces)
        report = junit(folder)
        seconds |= {k: v[0] for k, v in report.items()}
        still = [i for i in left if junit_key(i) not in report]
        stuck, left, limit = len(still) == len(left), still, limit / 2
        if stuck or not left:
            break
    (folder / "meta.json").write_text(json.dumps(meta | {"finished": True}))
    report = junit(folder)
    red = sorted(f"{c}::{n}" for (c, n), (_, outcome) in report.items() if outcome in ("failure", "error"))
    print(f"asked {len(ids)}, did not run {len(left)} (see {folder}/log_*.txt), red {len(red)}", *red[:40], sep="\n  ")
    if changed := [f for f in code.files if (folder / "src" / f).read_bytes() != (root / f).read_bytes()]:
        print("CHANGED while the pass ran, measure again:", *changed, sep="\n  ")
    if not any(f in code.deps for f, _, _ in arcs(folder)):
        msg = "no line of the source was reached: the tests run other code (env PYTHONPATH with {root}) or `source` is wrong"
        raise Refused(msg)


def function_of(context: str) -> str:
    """The test function of a context: `id|run` from pytest-cov, `id (call)` from a child process."""
    return re.sub(r"(?s)\[.*| \((?:setup|call|teardown)\)$", "", context.split("|")[0])


def unmeasured(folder: Path) -> dict[str, str]:
    """The tests that started a program of which no data came back: {test: the program}."""
    came_back: set[str] = set()
    for data in folder.glob("c.*"):  # pytest-cov merges the children's files into its own
        db = sqlite3.connect(f"file:{data}?mode=ro", uri=True)
        try:
            found = db.execute("select distinct context from context join arc on arc.context_id = context.id")
            came_back.update(function_of(c) for (c,) in found if function_of(c) != c and "|" not in c)
        except sqlite3.DatabaseError as broken:
            print(f"{data.name} not read: {broken}")
        finally:
            db.close()
    rows = [json.loads(line) for log in folder.glob("started_*.jsonl") for line in log.read_text().splitlines()]
    return {function_of(test): command for test, command in rows if function_of(test) not in came_back}


def arcs(folder: Path) -> dict[tuple[str, int, int], set[str]]:
    """(file, from line, to line) -> the test functions that ran it ('' for import time)."""
    meta = folder / "meta.json"
    if not meta.is_file():
        msg = f"no pass in {folder}: run `measure` first"
        raise Refused(msg)
    told = json.loads(meta.read_text())
    if told.get("finished") is False:  # a pass of before 28 December 2026 does not say
        msg = f"the pass in {folder} has not finished: wait for `measure`, or run it again if it was stopped"
        raise Refused(msg)
    root = told["root"].rstrip("/") + "/"
    out: dict[tuple[str, int, int], set[str]] = defaultdict(set)
    for data in sorted(folder.glob("c.*")):
        db = sqlite3.connect(f"file:{data}?mode=ro", uri=True)
        try:
            files = dict(db.execute("select id,path from file"))
            contexts = dict(db.execute("select id,context from context"))
            for f, c, a, b in db.execute("select file_id,context_id,fromno,tono from arc"):
                path = files[f]
                if path.startswith(root) or not os.path.isabs(path):  # relative: coverage's relative_files
                    out[path.removeprefix(root), a, b].add(function_of(contexts[c]))
        except sqlite3.DatabaseError as broken:  # a piece stopped while writing; its tests ran again
            print(f"{data.name} not read: {broken}")
        finally:
            db.close()
    return out


# --------------------------------------------------------------------------------------------------- table


def public_names(s: Settings, files: list[str]) -> dict[str, set[str]]:
    if not s.public:
        return {}
    git(s.repo, "rev-parse", "--verify", f"{s.public}^{{commit}}")
    there = set(git(s.repo, "ls-tree", "-r", "--name-only", "-z", s.public).split("\0"))
    return {
        f: {i.split("::")[-1] for i, _ in functions(f, git(s.repo, "show", f"{s.public}:{f}"))}
        for f in files
        if f in there
    }


def choose(reach: dict[str, set[object]], covered: set[object], tests: list[str]) -> dict[str, int]:
    """Greedy: take the test that adds most new branches until none adds any. {test: branches it added}."""
    heap = [(-len(reach[t] - covered), t) for t in tests if reach.get(t)]
    heapq.heapify(heap)
    needed = {}
    while heap:
        _, t = heapq.heappop(heap)
        new = len(reach[t] - covered)
        if not new:
            continue
        if heap and -new > heap[0][0]:
            heapq.heappush(heap, (-new, t))
            continue
        needed[t] = new
        covered |= reach[t]
    return needed


def area(s: Settings, test: str) -> str:
    file = test.split("::")[0]
    top = next((t.rstrip("/") + "/" for t in s.tests if file.startswith(t.rstrip("/") + "/")), "")
    rest = file[len(top) :]
    folder = rest.split("/")[0] if "/" in rest else "top"
    return next((name for name, folders in s.areas.items() if folder in folders), folder)


def table(s: Settings, args: list[str]) -> None:
    before = s.out / "before"
    code = Code(s, s.repo)
    judged = set(code.files)
    reach: dict[str, set[object]] = defaultdict(set)
    for arc, tests in arcs(before).items():
        if arc[0] in judged:  # not the lines of the test files: each test alone reaches its own, so none would be a repeat
            for t in tests - {""}:
                reach[t].add(arc)
    report = by_function(junit(before))
    if not reach:
        msg = f"the pass in {before} traced no test: was `measure` run with --cov-context=test?"
        raise Refused(msg)
    live = code.live()
    files = test_files(s, s.repo)
    public = public_names(s, files)
    by_hand = code.run_by_hand() - live
    standing = live | code.closure(by_hand)  # what only a person can call finished stays
    verdict: dict[str, Verdict] = {}
    lines, why, looks = {}, {}, {}
    silent = unmeasured(before)
    for f in files:
        source = (s.repo / f).read_text()
        imported = code.uses(s.repo / f, f)
        for t, node in functions(f, source):
            start = min([node.lineno, *(d.lineno for d in node.decorator_list)])
            lines[t] = node.end_lineno - start + 1
            named = next((g.why for g in s.finished if any(fnmatchcase(t, p) or fnmatchcase(f, p) for p in g.tests)), "")
            if t.split("::")[-1] in public.get(f, ()):
                verdict[t] = Verdict.PUBLIC
            elif named or (imported and not imported & standing):
                verdict[t] = Verdict.FINISHED
                why[t] = named or "imports only code that no live program imports"
                if imported & live:
                    looks[t] = sorted(imported & live)
            else:
                verdict[t] = Verdict.UNSEEN
    covered = set().union(*(reach[t] for t, v in verdict.items() if v is Verdict.PUBLIC and t in reach))
    ours = [t for t, v in verdict.items() if v is Verdict.UNSEEN and reach.get(t)]
    added = choose(reach, covered, ours)
    for t in ours:
        new = added.get(t, 0)
        verdict[t] = Verdict.REPEAT if not new else Verdict.NEAR if new <= s.near else Verdict.NEEDED

    record = {"verdict": verdict, "lines": lines, "added": added, "why": why, "looks": looks,
              "unsure": {t: c for t, c in silent.items() if verdict.get(t) in (Verdict.REPEAT, Verdict.NEAR)}}  # fmt: skip
    s.out.mkdir(parents=True, exist_ok=True)
    (s.out / "verdict.json").write_text(json.dumps(record))
    with (s.out / "verdict.csv").open("w") as out:
        writer = csv.writer(out)
        writer.writerow(["test", "verdict", "why finished", "new branches it reaches", "lines", "program not measured"])
        for t, v in sorted(verdict.items(), key=lambda x: (x[1], x[0])):
            writer.writerow([t, v, why.get(t, ""), added.get(t, ""), lines[t], silent.get(t, "")])
    used = {f"{d.as_posix()}/__init__.py" for f in live for d in Path(f).parents}  # a package with live members
    dead = sorted(set(code.files) - live - code.tops_packages - used)
    notes = {f: "  run by hand: a person says whether it is finished" for f in by_hand}
    notes |= {f: "  used by a program run by hand" for f in standing - live - by_hand}
    (s.out / "dead_modules.txt").write_text("".join(f"{f}{notes.get(f, '')}\n" for f in dead))
    text = write_table(s, verdict, why, report)
    text += (
        f"Repeats and near repeats that started a program of which no lines came back: {len(record['unsure']):,} "
        "(verdict.csv names the program). Such a test may reach more than is seen; a reader opens the program first.\n"
    )
    text += (
        f"\nFinished-work tests that import code a live program still imports: {len(looks)} (looked at one by one).\n"
        f"Modules that no live program imports: {len(dead)}, listed in dead_modules.txt; check that list, "
        f"since a user the settings do not name would hide there. {len(set(dead) & standing)} of them are run by hand or "
        f"used by such a program: their tests are finished work only where the settings say so.\n\n{NEXT}\n"
    )
    (s.out / "table.md").write_text(text)
    print(text)


def write_table(s: Settings, verdict: dict[str, Verdict], why: dict[str, str],
                report: dict[tuple[str, str], tuple[float, set[str]]]) -> str:  # fmt: skip
    rows: dict[str, Counter[Verdict]] = defaultdict(Counter)
    for t, v in verdict.items():
        rows[area(s, t)][v] += 1
    out = ["# Which tests would go (before any cut)\n", "| Area | Ours today | Go: finished work | Go: repeats | Left |",
           "|---|---|---|---|---|"]  # fmt: skip
    total: Counter[str] = Counter()
    for name in [*(a for a in s.areas if a in rows), *sorted(set(rows) - set(s.areas))]:
        c = rows[name]
        ours = c.total() - c[Verdict.PUBLIC]
        finished = c[Verdict.FINISHED]
        repeats = round((1 - s.keep_share) * c[Verdict.REPEAT]) + c[Verdict.NEAR]
        row = {"ours": ours, "finished": finished, "repeats": repeats, "left": ours - finished - repeats}
        total.update(row)
        out.append(f"| {name} | " + " | ".join(f"{v:,}" for v in row.values()) + " |")
    out.append("| Total | " + " | ".join(f"{total[k]:,}" for k in ("ours", "finished", "repeats", "left")) + " |")
    count = Counter(verdict.values())
    unrun = sum(1 for t in verdict if junit_key(t) not in report)
    red = sum(1 for t in verdict if report.get(junit_key(t), (0, set()))[1] & {"failure", "error"})
    groups = Counter(why.values())
    out += [
        "",
        "A count is of test functions; the cases of a parametrised test count once.",
        f"Public (another repository's, counted as kept, never touched): {count[Verdict.PUBLIC]:,}.",
        "Finished work: " + ("; ".join(f"{w} ({n:,})" for w, n in groups.most_common()) or "none") + ".",
        f"Repeats: {count[Verdict.REPEAT]:,} tests reach no branch that the tests kept before them do not reach. About "
        f"{s.keep_share:.0%} of them are expected to check an answer that would go wrong silently and to stay (an "
        "assumption until readers have read them).",
        f"Near repeats: {count[Verdict.NEAR]:,} reach at most {s.near} branches of their own; folded into another test "
        "or deleted, as a reader decides.",
        f"Needed: {count[Verdict.NEEDED]:,} reach more.",
        f"Not measured: {count[Verdict.UNSEEN]:,} tests reach no line that was seen (shell scripts, child processes, "
        f"skips); counted as left. Tests with no record in the pass: {unrun:,}; red in it: {red:,}.",
    ]
    return "\n".join(out) + "\n"


def verdicts(s: Settings) -> dict[str, Any]:
    path = s.out / "verdict.json"
    if not path.is_file():
        msg = f"no {path}: run `table` first"
        raise Refused(msg)
    return json.loads(path.read_text())


# --------------------------------------------------------------------------------------------------- parts


def parts(s: Settings, args: list[str]) -> None:
    record = verdicts(s)
    verdict, lines = record["verdict"], record["lines"]
    decisions, folder = s.out / "decisions", s.out / "parts"
    if decisions.is_dir() and any(decisions.iterdir()):
        msg = f"{decisions} already holds decisions: move them away before making new parts"
        raise Refused(msg)
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    decisions.mkdir(exist_ok=True)
    ask: dict[str, list[str]] = defaultdict(list)
    stays: dict[str, list[str]] = defaultdict(list)
    for t, v in verdict.items():
        file, name = t.split("::", 1)
        if v in (Verdict.REPEAT, Verdict.NEAR):
            ask[file].append(t)
        elif v != Verdict.FINISHED:
            stays[file].append(name)
    bins: list[tuple[list[int], list[str]]] = [([0], []) for _ in range(s.readers)]
    for f in sorted(ask, key=lambda f: -sum(lines[t] for t in ask[f])):
        size, members = min(bins, key=lambda b: b[0][0])
        size[0] += sum(lines[t] for t in ask[f])
        members.append(f)
    for number, (_, members) in enumerate((b for b in bins if b[1]), 1):
        out = []
        for f in sorted(members):
            source = (s.repo / f).read_text().split("\n")
            nodes = dict(functions(f, "\n".join(source)))
            out.append(f"\n######## FILE {f}\nSTAYS ({len(stays[f])}): " + ", ".join(stays[f]))
            for t in sorted(ask[f], key=lambda t: nodes[t].lineno):
                node = nodes[t]
                start = min([node.lineno, *(d.lineno for d in node.decorator_list)]) - 1
                kind = "NEAR-REPEAT" if verdict[t] == Verdict.NEAR else "REPEAT"
                out.append(f"\n--- {kind} {t}\n" + "\n".join(source[start : node.end_lineno]))
        (folder / f"part_{number}.txt").write_text("\n".join(out) + "\n")
        print(f"part_{number}: {len(members)} files, {sum(len(ask[f]) for f in members)} tests")
    finished = sorted(t for t, v in verdict.items() if v == Verdict.FINISHED)
    if finished:
        (folder / "part_finished.txt").write_text("".join(f"--- FINISHED {t}\n" for t in finished))
        with (decisions / "part_finished.csv").open("w") as out:
            writer = csv.writer(out)
            writer.writerow(["test", "decision", "reason"])
            for t in finished:
                live = record["looks"].get(t)
                writer.writerow([t, "look", "imports live " + " ".join(live)] if live else [t, "delete", record["why"][t]])
        print(f"part_finished: {len(finished)} tests, {len(record['looks'])} marked `look`: settle each as keep or delete")
    brief = (Path(__file__).parent / "reader_brief.md").read_text().replace("{keep_share}", f"{s.keep_share:.0%}")
    (folder / "reader_brief.md").write_text(brief)
    print(f"Give each reader {folder}/reader_brief.md and one part; decisions go to {decisions}/<part>.csv.")


# ----------------------------------------------------------------------------------------------------- cut


def first_line(node: ast.stmt, lines: list[str]) -> int:
    """The node's first line (from 0), its decorators and the comments right above it included."""
    at = min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", []))]) - 1
    while at and lines[at - 1].lstrip().startswith("#"):
        at -= 1
    return at


def without(source: str, spans: list[tuple[int, int]]) -> str:
    """The source without the spans of lines, nor the blank lines after each."""
    lines = source.split("\n")
    for a, b in sorted(spans, reverse=True):
        end = b
        while end < len(lines) and not lines[end].strip():
            end += 1
        del lines[a:end]
    return "\n".join(lines).rstrip("\n") + "\n"


def drop_tests(source: str, names: set[tuple[str, ...]]) -> tuple[str, int]:
    """The source without the tests named, and how many were found. A class left empty goes as a whole."""
    lines = source.split("\n")
    spans: list[tuple[int, int]] = []
    found = 0

    def walk(body: list[ast.stmt], prefix: tuple[str, ...]) -> bool:
        """Whether nothing but a docstring is left of the body."""
        nonlocal found
        left = 0
        for node in body:
            path = (*prefix, getattr(node, "name", ""))
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and path in names:
                spans.append((first_line(node, lines), node.end_lineno or node.lineno))
                found += 1
            elif isinstance(node, ast.ClassDef) and any(n[: len(path)] == path for n in names):
                before = len(spans)
                if walk(node.body, path):
                    del spans[before:]
                    spans.append((first_line(node, lines), node.end_lineno or node.lineno))
                else:
                    left += 1
            elif not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
                left += 1
        return left == 0

    walk(ast.parse(source).body, ())
    return without(source, spans), found


def names_of(node: ast.stmt) -> list[str]:
    """The names that a module-level statement defines."""
    if isinstance(node, DEFS):
        return [node.name]
    targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
    return [t.id for t in targets if isinstance(t, ast.Name)]


def drop_unused(source: str, read_elsewhere: set[str]) -> str:
    """The source without module-level names that nothing in the file, nor another test file, mentions."""
    while True:
        lines, words, spans = source.split("\n"), defaultdict(int), []
        for word in re.findall(r"\w+", source):
            words[word] += 1
        for node in ast.parse(source).body:
            names = names_of(node)
            if not names or any(n.startswith(("test_", "Test", "__", "pytest")) or n in read_elsewhere for n in names):
                continue
            text = "\n".join(lines[first_line(node, lines) : node.end_lineno])
            if "autouse=True" in text.split("def ")[0]:
                continue
            own = re.findall(r"\w+", text)
            if all(words[n] == own.count(n) for n in names):
                spans.append((first_line(node, lines), node.end_lineno or node.lineno))
        if not spans:
            return source
        source = without(source, spans)


def is_imported(path: Path, every: dict[Path, str]) -> bool:
    pattern = re.compile(rf"(?:from|import)\s+[\w.]*\b{path.stem}\b")
    return any(pattern.search(text) for p, text in every.items() if p != path)


def test_sources(s: Settings, tree: Path) -> dict[Path, str]:
    return {p: p.read_text() for t in s.tests for p in (tree / t).rglob("*.py")}


def check_worktree(s: Settings, tree: Path) -> None:
    """Refuse anything but a linked worktree of the settings' repository with no unstaged change to its tests."""
    here, common = (
        Path(git(tree, "rev-parse", "--path-format=absolute", flag).strip()).resolve()
        for flag in ("--git-dir", "--git-common-dir")
    )
    theirs = Path(git(s.repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()).resolve()
    if here == common or common != theirs or tree == s.repo:
        msg = f"{tree} is not a linked worktree of {s.repo}: cut only in one made with `git worktree add`"
        raise Refused(msg)
    if git(tree, "diff", "--name-only", "--", *s.tests).strip():
        msg = f"{tree} has unstaged changes under {', '.join(s.tests)}: stage or drop them first"
        raise Refused(msg)


def decided(s: Settings, chosen: list[str]) -> list[dict[str, str]]:
    """The rows of the decision files, each file checked against its part; every fault at once."""
    rows, faults = [], []
    names = [f"part_{c}" for c in chosen] or sorted(p.stem for p in (s.out / "parts").glob("part_*.txt"))
    if not names:
        msg = "no parts: run `parts` first"
        raise Refused(msg)
    for name in names:
        part, file = s.out / "parts" / f"{name}.txt", s.out / "decisions" / f"{name}.csv"
        if not part.is_file() or not file.is_file():
            faults.append(f"{name}: needs both {part} and {file}")
            continue
        with file.open() as source:
            own = list(csv.DictReader(source))
        asked, given = Counter(ASKED.findall(part.read_text())), Counter(r.get("test", "") for r in own)
        if asked != given:
            faults.append(f"{name}: decisions are not the part's tests ({(asked - given).total()} missing, "
                          f"{(given - asked).total()} not asked)")  # fmt: skip
        bad = [r for r in own if str(r.get("decision")).split(":")[0] not in set(Decision)]
        if bad:
            faults.append(f"{name}: {len(bad)} rows are not keep, delete or fold:<test>, e.g. {bad[0]}")
        rows += own
    if faults:
        msg = "decision files refused, nothing cut:\n  " + "\n  ".join(faults)
        raise Refused(msg)
    return rows


def cut(s: Settings, args: list[str]) -> None:
    if not args:
        msg = "cut needs the worktree to cut in"
        raise Refused(msg)
    tree = Path(args[0]).resolve()
    check_worktree(s, tree)
    rows = decided(s, args[1:])
    by_file: dict[str, set[tuple[str, ...]]] = defaultdict(set)
    for r in rows:
        if r["decision"] == Decision.DELETE:
            file, *names = r["test"].split("::")
            by_file[file].add(tuple(names))
    every = test_sources(s, tree)
    changes, missing = {}, []
    for file, names in sorted(by_file.items()):
        path = tree / file
        source, found = drop_tests(every.get(path, ""), names)
        if found != len(names):
            missing.append(f"{file}: {found} of {len(names)}")
            continue
        imported = is_imported(path, every)
        if not count(file, source) and not imported:
            changes[path] = None
            continue
        others = "\n".join(t for p, t in every.items() if p != path)
        changes[path] = drop_unused(source, set(re.findall(r"\w+", others)) if imported else set())
    if missing:
        msg = "tests not found (already cut, or the file changed), nothing cut:\n  " + "\n  ".join(missing)
        raise Refused(msg)
    for path, source in changes.items():
        if source is None:
            path.unlink()
        else:
            path.write_text(source)
    git(tree, "add", "-u", "--", *s.tests)
    tidy(s, tree)
    folds = sum(r["decision"].startswith(Decision.FOLD) for r in rows)
    print(f"{sum(map(len, by_file.values()))} tests deleted, staged and not committed. {folds} to fold by hand (the "
          f"decision files name the test that takes each). Next: measure {tree}")  # fmt: skip
    after = held(tree, git(tree, "write-tree").strip())  # every test file of the index, as the guard counts it
    shared = git(s.repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    print(f"the new limit, for ~/.claude/config/test_limits.toml once the folds are done (round `lines` up, for edits "
          f"of old tests):\n[{Path(shared).parent.name}]\ntests = {after.tests}\nlines = {after.lines}")  # fmt: skip


def tidy(s: Settings, tree: Path) -> None:
    """Unused imports, test files that hold no test and that nothing imports, empty folders; until nothing changes."""

    def changed() -> list[str]:  # only what the cut touched: never a reformat of the whole test folder
        return git(tree, "diff", "--cached", "--name-only", "--diff-filter=M", "--", *s.tests).split()

    folders = [t for t in s.tests if (tree / t).is_dir()]
    ruff = s.command(s.ruff)
    have_ruff = shutil.which(ruff[0]) is not None
    removed = True
    while removed:
        removed = False
        if have_ruff and (files := [f for f in changed() if f.endswith(".py")]):
            subprocess.run([*ruff, "check", "--isolated", "--select", "F401", "--fix", "-q", *files], cwd=tree,
                           capture_output=True, check=False)  # fmt: skip
        every = test_sources(s, tree)
        for path, text in every.items():
            if is_test_file(path.name) and not count(path.name, text) and not is_imported(path, every):
                git(tree, "rm", "-qf", "--ignore-unmatch", "--", str(path))
                removed = True
        for folder in sorted((p for t in folders for p in (tree / t).rglob("*") if p.is_dir()), reverse=True):
            held_files = git(tree, "ls-files", "--", str(folder)).split() if folder.is_dir() else []
            if held_files and all(Path(h).name == "__init__.py" for h in held_files):
                git(tree, "rm", "-rqf", "--", str(folder))
                removed = True
        git(tree, "add", "-u", "--", *s.tests)
    formatter = s.command(s.format) if s.format else [*ruff, "format", "-q"]
    if (have_ruff or s.format) and (files := [f for f in changed() if f.endswith(".py")]):
        subprocess.run([*formatter, *files], cwd=tree, capture_output=True, check=False)
        git(tree, "add", "-u", "--", *s.tests)
    elif not have_ruff:
        print(f"no `{s.ruff[0]}`: unused imports were not removed")


# ------------------------------------------------------------------------------------------------- compare


def follow(old: Path, new: Path) -> dict[int, int] | None:
    """Old line number -> new one, by the text of the lines; None when the file did not change."""
    a, b = (p.read_text(errors="replace").split("\n") for p in (old, new))
    if a == b:
        return None
    blocks = difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks()
    return {m.a + k + 1: m.b + k + 1 for m in blocks for k in range(m.size)}


def compare(s: Settings, args: list[str]) -> None:
    before, after = s.out / "before", s.out / "after"
    old, new = arcs(before), arcs(after)
    finished = {t for t, v in verdicts(s)["verdict"].items() if v == Verdict.FINISHED}
    deleted: set[str] = set()
    for file in (s.out / "decisions").glob("part_*.csv"):
        with file.open() as source:
            deleted |= {r["test"] for r in csv.DictReader(source) if r["decision"] == Decision.DELETE}
    ran_before, ran_after = by_function(junit(before)), by_function(junit(after))

    def state(test: str) -> str:
        """What became of a kept test in the second pass: a test that passed before must pass again."""
        was = ran_before.get(junit_key(test), (0, set()))[1]
        now = ran_after.get(junit_key(test), (0, set()))[1]
        return "ran" if "passed" in now or "passed" not in was else "skipped, failed or not run"

    maps: dict[str, dict[int, int] | None] = {}
    lost: dict[str, list] = defaultdict(list)
    total: Counter[str] = Counter()
    gone: set[str] = set()
    for (f, a, b), tests in old.items():
        if not (after / "src" / f).is_file():
            gone.add(f)
            continue
        total[f] += 1
        if f not in maps:
            maps[f] = follow(before / "src" / f, after / "src" / f)
        m = maps[f]
        if m is not None:
            # A negative number is the entry or exit of the block that starts on that line.
            a, b = (-m[-n] if n < 0 and -n in m else m.get(n) if n > 0 else n if n == 0 else None for n in (a, b))
            if a is None or b is None:
                continue  # the line itself is gone or changed
        if (f, a, b) not in new:
            lost[f].append([a, b, sorted(t for t in tests if t)])
    by: Counter[str] = Counter()
    broken: set[str] = set()
    for rows in lost.values():
        for *_, tests in rows:
            kept = {state(t) for t in tests if t not in deleted}
            broken |= {t for t in tests if t not in deleted and state(t) != "ran"}
            if "ran" in kept:
                by["a kept test that ran again reached it"] += 1
            elif kept:
                by[f"only kept tests {' or '.join(sorted(kept))} in the second pass"] += 1
            elif tests:
                by["only finished work" if set(tests) <= finished else "only deleted tests"] += 1
            else:
                by["import time only"] += 1
    (s.out / "lost.json").write_text(json.dumps(lost, indent=0))
    print(f"branches reached before in files still there {sum(total.values())}, lost {sum(map(len, lost.values()))}; "
          f"files gone {len(gone)}")  # fmt: skip
    print("lost, by who reached them:", dict(by))
    changed = sorted(f for f, m in maps.items() if m is not None)
    if changed:
        print(f"{len(changed)} files CHANGED between the passes (lines followed by their text, a changed line not "
              "judged):", *changed[:20], sep="\n  ")  # fmt: skip
    if broken:
        print(f"{len(broken)} kept tests passed in the first pass and not in the second:", *sorted(broken)[:20],
              sep="\n  ")  # fmt: skip
    for f, rows in sorted(lost.items(), key=lambda x: -len(x[1]))[:40]:
        print(f"{len(rows):5d} of {total[f]:5d}  {f}")


STEPS = {"measure": measure, "table": table, "parts": parts, "cut": cut, "compare": compare}


def main() -> int:
    if len(sys.argv) < 3 or sys.argv[2] not in STEPS:
        print(__doc__, file=sys.stderr)
        return 2
    path = Path(os.environ.get("TEST_CUT_SETTINGS") or Path.home() / ".claude/config/test_cut.toml")
    if not path.is_file():
        print(f"refused: no settings at {path}: copy projects.example.toml there and name your project", file=sys.stderr)
        return 1
    try:
        STEPS[sys.argv[2]](Settings.load(path, sys.argv[1]), sys.argv[3:])
    except Refused as refusal:
        print(f"refused: {refusal}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
