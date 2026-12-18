#!/usr/bin/env bash
# Self-test for worktree_location_guard.sh. Usage: bash test_worktree_location_guard.selftest.sh [guard.sh]
# Pass a broken copy as $1 to watch it fail. Exits non-zero when any case fails.
set -uo pipefail
GUARD="${1:-$(dirname "$(readlink -f "$0")")/worktree_location_guard.sh}"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
export CLAUDE_CONFIG_DIR="$T/cfg"; mkdir -p "$CLAUDE_CONFIG_DIR" "$T/dev" "$T/cache"
LOG="$CLAUDE_CONFIG_DIR/worktree_location_guard.log"
git init -q -b main "$T/dev/proj"
git -C "$T/dev/proj" -c user.email=t@t -c user.name=t commit -q --allow-empty -m base
fail=0

payload() { python3 -c 'import json,sys; print(json.dumps({"cwd": sys.argv[1], "tool_input": {"command": sys.argv[2]}}))' "$1" "$2"; }
check() {  # name, expected exit, cwd, command  [roots override]
  out="$(payload "$3" "$4" | WORKTREE_GUARD_SYNCED_ROOTS="${5-$T/dev}" bash "$GUARD" 2>&1)"; rc=$?
  if [ "$rc" -ne "$2" ]; then echo "FAIL $1: exit $rc, expected $2"; echo "$out" | head -3; fail=1
  else echo "ok   $1 (exit $rc)"; fi
}
P="$T/dev/proj"
check "sibling worktree from the repo -> block"            2 "$P" 'git worktree add ../proj-x -b x HEAD'
grep -q "$P/.claude/worktrees/proj-x" <<<"$out" && echo "ok   block names the corrected path" \
  || { echo "FAIL block lacks the corrected path"; fail=1; }
check "cd into the repo first, then sibling -> block"     2 "$T" "cd $P && git worktree add ../proj-y"
check "git -C repo, relative path resolved there -> block" 2 "$T" "git -C $P worktree add ../proj-z"
check ".worktrees inside the repo -> block"                2 "$P" 'git worktree add .worktrees/w -b w'
check "move into the synced tree -> block"                 2 "$P" 'git worktree move .claude/worktrees/a ../proj-moved'
check "behind a timeout prefix -> block"                   2 "$P" 'timeout 60 git worktree add ../proj-t'
check "inside bash -c -> block"                            2 "$P" "bash -c 'git worktree add ../proj-b'"
check ".claude/worktrees inside the repo -> allow"         0 "$P" 'git worktree add .claude/worktrees/ok -b ok'
check "outside the synced roots -> allow"                  0 "$P" "git worktree add $T/cache/proj/wt"
check "worktree list -> allow"                             0 "$P" 'git worktree list'
check "quoted mention in grep -> allow"                    0 "$P" 'grep -n "git worktree add ../x" notes.md'
check "mention in a heredoc body -> allow"                 0 "$P" $'cat > n.md <<EOF\ngit worktree add ../x\nEOF'
check "unexpanded variable path -> allow"                  0 "$P" 'git worktree add "$WT" -b v'
cp "$LOG" "$T/earlier.log"; : > "$LOG"
check "no worktree word -> allow"                          0 "$P" 'ls -la'
[ ! -s "$LOG" ] && echo "ok   fast path writes no log line" || { echo "FAIL fast path logged"; fail=1; }
# Where the complaint came from: the command a project's brief gave its workers, against a real repository in ~/dev.
REAL="$(find "$HOME/dev" -mindepth 2 -maxdepth 3 -name .git -type d -print -quit 2>/dev/null)"; REAL="${REAL%/.git}"
if [ -n "$REAL" ]; then
  check "a real brief command against a real repository -> block" 2 "$HOME" \
    "cd $REAL && git worktree add ../${REAL##*/}-pattern-tables -b pattern-tables HEAD" ""
fi
for want in "BLOCK add" "BLOCK move" "PASS .claude/worktrees" "PASS outside synced roots" "PASS unresolved path" "PASS no worktree add/move"; do
  cat "$T/earlier.log" "$LOG" | grep -q "$want" \
    && echo "ok   log has '$want'" || { echo "FAIL log lacks '$want'"; fail=1; }
done
[ "$fail" -eq 0 ] && echo "ALL PASS" || echo "SOME FAILED"
exit "$fail"
