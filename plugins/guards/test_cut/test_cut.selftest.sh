#!/usr/bin/env bash
# Self-test of the test cut on a small made-up repository: every step, from the first pass to the comparison. Run by
# hand:   bash test_cut.selftest.sh
# TOOL=<test_cut.py> runs the same cases against another copy (beside which ../hooks/test_growth_check.py lies);
# TEST_CUT_PYTHON names a python command that has pytest and pytest-cov (default: uv fetches them).
set -u
TOOL="${TOOL:-$(cd "$(dirname "$0")" && pwd)/test_cut.py}"
PY="${TEST_CUT_PYTHON:-uv run --no-project --with pytest --with pytest-cov python}"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
export PYTHONDONTWRITEBYTECODE=1 TEST_CUT_SETTINGS="$T/projects.toml"
R="$T/repo"; W="$T/cut"; O="$T/out"; git init -q "$R" && git -C "$R" config user.email t@t && git -C "$R" config user.name t
mkdir -p "$R/src/pkg" "$R/tests"; : > "$R/src/pkg/__init__.py"
printf 'def sign(x):\n    if x < 0:\n        return "negative"\n    return "positive"\n' > "$R/src/pkg/live.py"
printf 'from pkg.live import sign\n\nprint(sign(1))\n' > "$R/src/pkg/main.py"
printf 'def old():\n    return 1\n' > "$R/src/pkg/dead.py"                       # a module nobody uses
printf 'from pkg.dead import old\n\n\ndef test_old():\n    assert old() == 1\n' > "$R/tests/test_dead.py"
# A command of its own has no importer by design: only a person can say that its work is finished.
printf 'def double(x):\n    return 2 * x\n\n\nif __name__ == "__main__":\n    print(double(1))\n' > "$R/src/pkg/tool.py"
printf 'from pkg.tool import double\n\n\ndef test_double():\n    assert double(2) == 4\n' > "$R/tests/test_tool.py"
# A program that the tests only start: its branches are reached in a child process alone.
printf 'import sys\n\nif sys.argv[1] == "a":\n    print("one")\nelse:\n    print("two")\n' > "$R/src/pkg/started.py"
cat > "$R/tests/test_z_child.py" <<'PYTEST'
import subprocess
import sys

from pkg.live import sign

PROGRAM = "src/pkg/started.py"


def test_child_a():
    assert subprocess.run([sys.executable, PROGRAM, "a"], capture_output=True).stdout == b"one\n"


def test_child_a_again():
    assert subprocess.run([sys.executable, PROGRAM, "a"], capture_output=True).stdout == b"one\n"


def test_child_b():
    assert subprocess.run([sys.executable, PROGRAM, "b"], capture_output=True).stdout == b"two\n"


def test_child_not_seen():
    assert sign(-1)  # as test_sign_negative, which is chosen first by its name
    assert subprocess.run([sys.executable, PROGRAM, "b"], capture_output=True, env={}).stdout == b"two\n"
PYTEST
# Two folders with a conftest.py each: in one piece they are the same module `conftest`.
for d in one two; do
    mkdir "$R/tests/$d"; printf 'NAME = "%s"\n' "$d" > "$R/tests/$d/conftest.py"
    printf 'from conftest import NAME\n\n\ndef test_name_%s():\n    assert NAME == "%s"\n' "$d" "$d" > "$R/tests/$d/test_name_$d.py"
done
cat > "$R/tests/test_live.py" <<'PYTEST'
from pkg.live import sign


def test_sign_positive():
    assert sign(1) == "positive"


def test_sign_positive_again():
    assert sign(2) == "positive"


def test_sign_negative():
    assert sign(-1) == "negative"
PYTEST
# A program in the top folder, named as source: it may be imported only once in a process (as numpy may).
printf 'import sys\n\nassert not hasattr(sys, "top_seen")\nsys.top_seen = True\n\n\ndef top():\n    return 3\n' > "$R/top.py"
printf 'from top import top\n\n\ndef test_top():\n    assert top() == 3\n' > "$R/tests/test_top.py"
git -C "$R" add -A && git -C "$R" commit -qm init && git -C "$R" worktree add -q --detach "$W"
{ printf '[projects.toy]\nrepo = "%s"\nout = "%s"\nsource = ["src", "top.py"]\nentries = ["pkg.main", "src/pkg/started.py", "top.py"]\nnear = 1\nreaders = 1\n' "$R" "$O"
  printf 'python = [%s]\nenv = { PYTHONPATH = "{root}/src:{root}" }\n' "$(printf '"%s",' $PY)"; } > "$TEST_CUT_SETTINGS"

fails=0
ok()   { echo "ok   $1"; }
bad()  { echo "FAIL $1"; fails=$((fails + 1)); [ -n "${said:-}" ] && printf '%s\n' "$said" | tail -15; }
step() {  # expected-exit  step  args...  -> $said holds what it printed
    local want=$1; shift
    said=$(python3 "$TOOL" toy "$@" 2>&1); local got=$?
    local shown="${*//$T/\$T}"
    [ "$got" = "$want" ] && ok "want $want got $got  $shown" || bad "want $want got $got  $shown"
}
has()  { grep -q -- "$2" "$1" 2>/dev/null && ok "$3" || bad "$3"; }
lacks(){ grep -q -- "$2" "$1" 2>/dev/null && bad "$3" || ok "$3"; }

# Which of two equal tests stays is the program's choice; one and only one of them is the repeat.
twins() { grep -cE "$2" "$1"; }
step 0 measure
grep -q 'did not run 0 .*red 0' <<<"$said" && ok "every test ran and passed in the first pass" || bad "every test ran and passed in the first pass"
[ "$(grep -c ' pieces, ' <<<"$said")" = 1 ] && ok "folders with their own conftest.py needed no second round" \
    || bad "folders with their own conftest.py needed no second round"
sed -i.old 's/"finished": true/"finished": false/' "$O/before/meta.json"; step 1 table   # a pass still running is not a table
mv "$O/before/meta.json.old" "$O/before/meta.json"
step 0 table
[ "$(twins "$O/verdict.csv" 'test_child_a(_again)?,needed')" = 1 ] && has "$O/verdict.csv" 'test_child_b,needed' \
    "branches reached in a child process count for the test that started it" || bad "branches reached in a child process count for the test that started it"
[ "$(twins "$O/verdict.csv" 'test_child_a(_again)?,repeat')" = 1 ] \
    && ok "a repeat through a child process is a repeat" || bad "a repeat through a child process is a repeat"
has "$O/verdict.csv" 'test_child_not_seen,repeat.*started.py b' "a child without data is named beside its test"
has "$O/verdict.csv" 'test_old,finished work'            "the test of the unused module is finished work"
[ "$(twins "$O/verdict.csv" 'test_sign_positive(_again)?,repeat')" = 1 ] \
    && ok "one of the two equal tests is a repeat" || bad "one of the two equal tests is a repeat"
has "$O/verdict.csv" 'test_sign_negative,needed'         "the test that alone reaches a branch is needed"
has "$O/verdict.csv" 'test_double,needed'                "the test of a program run by hand is not called finished"
[ "$(cat "$O/dead_modules.txt" 2>/dev/null)" = "$(printf 'src/pkg/dead.py\nsrc/pkg/tool.py  run by hand: a person says whether it is finished')" ] \
    && ok "both modules without an importer are listed, the program as such" || bad "both modules without an importer are listed, the program as such"
step 0 parts
step 1 cut "$W"                                                       # the reader has not decided yet: nothing goes
has "$W/tests/test_dead.py" test_old "an unfinished decision file cuts nothing"
# A reader who deletes every test asked about: what the measurement wrongly asks about is then lost.
{ echo test,decision,reason; sed -nE 's/^--- (REPEAT|NEAR-REPEAT) (.*)$/\2,delete,x/p' "$O/parts/part_1.txt"; } > "$O/decisions/part_1.csv"
step 1 cut "$R"                                                       # never outside a linked worktree
step 0 cut "$W"
[ ! -e "$W/tests/test_dead.py" ] && ok "the finished work's test file is gone" || bad "the finished work's test file is gone"
[ "$(twins "$W/tests/test_live.py" 'def test_sign_positive')" = 1 ] \
    && ok "one of the two equal tests is left" || bad "one of the two equal tests is left"
has "$W/tests/test_live.py" 'def test_sign_negative'         "the test that alone reaches a branch is kept"
has "$W/tests/test_tool.py" 'def test_double'               "the test of the program run by hand is kept"
grep -q 'tests = 8$' <<<"$said" && ok "the new limit is what is left" || bad "the new limit is what is left"
grep -q 'no lines came back: 1 ' "$O/table.md" \
    && ok "the table says which repeats may be unmeasured" || bad "the table says which repeats may be unmeasured"
[ "$(twins "$R/tests/test_live.py" 'def test_sign_positive')" = 2 ] \
    && ok "the repository itself is untouched" || bad "the repository itself is untouched"
step 0 measure "$W"
step 0 compare
# Only the unused module may lose anything: its lines in the finished test, and on import.
left=$(sed -n "s/^lost, by who reached them: //p" <<<"$said" | sed -E "s/'(only finished work|import time only)': [0-9]+(, )?//g")
files=$(grep -E '^ +[0-9]+ of +[0-9]+  ' <<<"$said" | awk '{print $NF}')
[ "$left" = "{}" ] && [ "$files" = "src/pkg/dead.py" ] \
    && ok "only the unused module's lines are no longer reached" || bad "only the unused module's lines are no longer reached"
exit "$fails"
