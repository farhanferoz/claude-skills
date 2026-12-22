#!/usr/bin/env bash
# PreToolUse(Bash): a git worktree must not be created (or moved) inside the synced tree.
#
# WHY (measured 2026-12-08, workspace-sync): ~/dev is shared by Syncthing with the NAS and the
# laptop. Worker worktrees made next to their repository (`git worktree add ../<repo>-<task>`)
# are full checkouts (3,500-9,000 files) that live 2 minutes to 2 hours. Each one was uploaded
# to the NAS, sent to the laptop, deleted on both, and left a deleted-file record on the NAS
# for 30 days: 21 worktrees of one project in 5 days = ~28,000 deletions a day, 98.5% of the
# NAS's deleted records (792,397). The sibling path was taught by agent_worktree_base_guard's
# own refusal message (2026-11-21). Claude Code's own folder, <repo>/.claude/worktrees/, has
# been never-synced since 2026-10-16, so that is where every worktree inside ~/dev goes.
#
# WHAT IT DECIDES: `git ... worktree add <path>` and `git ... worktree move <wt> <path>`, read
# as command words and argument tokens (lib/command_words.py), with the path resolved against
# the session's cwd, any earlier `cd`/`pushd` on the line and `git -C`. Under a synced root
# (default ~/dev; WORKTREE_GUARD_SYNCED_ROOTS, colon-separated, for tests and other hosts) only
# a path inside `<anything>/.claude/worktrees/` passes; anywhere outside the synced roots passes.
# A path holding an unexpanded variable cannot be resolved and passes (logged as such).
# Every decision on a command that mentions `worktree` is logged, allows included, to
# ${CLAUDE_CONFIG_DIR:-~/.claude}/worktree_location_guard.log.
#
# COST: every other Bash call exits on the first `case` below (no python, no log).

input="$(cat 2>/dev/null)" || exit 0
case "$input" in *worktree*) ;; *) exit 0 ;; esac

HOOK_LIB="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/lib" python3 -I -c "$(cat <<'PY'
import json, os, re, shlex, subprocess, sys, time
sys.path.insert(0, os.environ["HOOK_LIB"])
from command_words import commands

LOG = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"),
                   "worktree_location_guard.log")
ROOTS = [os.path.realpath(os.path.expanduser(p))
         for p in (os.environ.get("WORKTREE_GUARD_SYNCED_ROOTS") or "~/dev").split(":") if p]
# git global options that take the next word as their value (git(1), a fact)
GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
# `git worktree add` options that take a value (git-worktree(1), a fact)
ADD_VALUE_OPTS = {"-b", "-B", "--reason"}
BLOCK = 2  # exit status that makes Claude Code refuse the call and show stderr


def log(line: str) -> None:
    try:
        with open(LOG, "a") as fh:
            fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {line}\n")
    except OSError:
        pass


def resolve(base: str, path: str) -> str | None:
    """Absolute, symlink-resolved path, or None when it holds an unexpanded variable."""
    home = os.path.expanduser("~")
    path = re.sub(r"^\$\{HOME\}|^\$HOME", home, path)
    path = os.path.expanduser(path)
    if "$" in path or "`" in path:
        return None
    return os.path.realpath(os.path.join(base, path))


def synced_root(path: str) -> str | None:
    return next((r for r in ROOTS if path == r or path.startswith(r + "/")), None)


def in_claude_worktrees(path: str) -> bool:
    parts = path.split("/")
    return any(parts[k] == ".claude" and parts[k + 1] == "worktrees" and k + 2 < len(parts)
               for k in range(len(parts) - 1))


def main_repo(cwd: str) -> str | None:
    """The main checkout that owns this repository (the parent of its common .git dir)."""
    try:
        out = subprocess.run(["git", "-C", cwd, "rev-parse", "--path-format=absolute",
                              "--git-common-dir"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    common = out.stdout.strip()
    return os.path.dirname(common) if out.returncode == 0 and common.endswith("/.git") else None


def worktree_target(args: list[str], cwd: str):
    """(verb, git cwd, index of the path argument, path) for worktree add/move, else None."""
    i, gcwd = 0, cwd
    while i < len(args):
        a = args[i]
        if a in GIT_VALUE_OPTS:
            if a == "-C" and i + 1 < len(args):
                gcwd = resolve(gcwd, args[i + 1]) or gcwd
            i += 2
        elif a.startswith("-"):
            i += 1
        else:
            break
    if args[i:i + 1] != ["worktree"] or i + 1 >= len(args):
        return None
    verb, rest, k = args[i + 1], args[i + 2:], i + 2
    positional, j = [], 0
    while j < len(rest):
        a = rest[j]
        if a == "--":
            positional += [(k + n, rest[n]) for n in range(j + 1, len(rest))]
            break
        if a in ADD_VALUE_OPTS and verb == "add":
            j += 2
            continue
        if not a.startswith("-"):
            positional.append((k + j, a))
        j += 1
    want = {"add": 0, "move": 1}.get(verb)
    if want is None or len(positional) <= want:
        return None
    idx, path = positional[want]
    return verb, gcwd, idx, path


try:
    payload = json.loads(sys.stdin.read())
except ValueError:
    sys.exit(0)
cmd = (payload.get("tool_input") or {}).get("command") or ""
cwd = str(payload.get("cwd") or os.getcwd())
found = False
for c in commands(cmd):
    if c.name in ("cd", "pushd") and c.args and c.args[0] != "-":
        cwd = resolve(cwd, c.args[0]) or cwd
        continue
    if c.name != "git":
        continue
    hit = worktree_target(c.args, cwd)
    if not hit:
        continue
    found = True
    verb, gcwd, idx, raw = hit
    target = resolve(gcwd, raw)
    if target is None:
        log(f"PASS unresolved path {raw!r}: {cmd[:160]!r}")
        continue
    root = synced_root(target)
    if root is None:
        log(f"PASS outside synced roots {target}")
        continue
    if in_claude_worktrees(target):
        log(f"PASS .claude/worktrees {target}")
        continue
    repo = main_repo(gcwd) or main_repo(os.path.dirname(target))
    better = f"{repo or '<repo>'}/.claude/worktrees/{os.path.basename(target.rstrip('/'))}"
    fixed = c.args[:idx] + [better] + c.args[idx + 1:]
    log(f"BLOCK {verb} {target} (suggested {better}): {cmd[:160]!r}")
    sys.stderr.write(
        f"Blocked: `git worktree {verb}` would put a worktree at {target}, inside the synced "
        f"tree {root}.\n"
        "Syncthing then uploads the whole checkout to the NAS and the laptop and deletes it again "
        "when the worktree goes (measured 2026-12-08: ~28,000 deletions a day from worker "
        "worktrees, 98.5% of the NAS's deleted records). <repo>/.claude/worktrees/ is never synced.\n"
        "DO INSTEAD, either:\n"
        f"  git {' '.join(shlex.quote(a) for a in fixed)}\n"
        "  or dispatch the worker with Agent `isolation: \"worktree\"`: it creates the worktree in "
        ".claude/worktrees/ and starts it from your current HEAD (setting worktree.baseRef = head).\n"
        "Remove the worktree when its branch is merged. If this block is wrong here, say so and ask.\n")
    sys.exit(BLOCK)
if not found:
    log(f"PASS no worktree add/move: {cmd[:160]!r}")
PY
)" <<<"$input"
