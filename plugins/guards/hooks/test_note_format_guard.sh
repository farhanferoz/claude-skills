#!/usr/bin/env bash
# Exercises note_format_guard.sh on the 29 Nov 2026 failure shapes (a hard-wrapped paragraph, a ```math fence) and the
# shapes that must pass (one line per paragraph, $$ blocks, lists, tables, a note outside any vault, Edit fragments).
#   bash test_note_format_guard.sh                                  # expect ALL PASS
#   CCLAUDE_NOTE_FORMAT_MODE=off bash test_note_format_guard.sh     # expect the refusals to FAIL (the gate can fail)
set -u
HOOK="$(dirname "$(readlink -f "$0")")/note_format_guard.sh"
T=$(mktemp -d "$HOME/.cache/note-format-fixture.XXXXXX")
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/cfg" "$T/vault/.obsidian" "$T/vault/design" "$T/plain"
export CLAUDE_CONFIG_DIR="$T/cfg"
FAILED=0
run() {  # $1 tool (Write|Edit) $2 path $3 text
  python3 -c 'import json,sys; k="content" if sys.argv[1]=="Write" else "new_string"
print(json.dumps({"tool_name":sys.argv[1],"tool_input":{"file_path":sys.argv[2],k:sys.argv[3]}}))' "$1" "$2" "$3" \
    | bash "$HOOK" >/dev/null 2>&1; echo $?
}
check() { got=$(run "$2" "$3" "$4"); if [ "$got" = "$5" ]; then echo "  PASS  $1 (exit $got)"; else echo "  FAIL  $1 (expected $5, got $got)"; FAILED=1; fi; }
N="$T/vault/design/note.md"
WRAPPED=$'# Title\n\nThe offset carry-over for consecutive scored leads is the entry of the lead-correlation\nmatrix, and a value of 1 means members keep their position.\n'
ONELINE=$'# Title\n\nThe offset carry-over for consecutive scored leads is the entry of the lead-correlation matrix.\n\nA second paragraph.\n'
FENCE=$'Text.\n\n```math\nx = 1\n```\n'
DOLLARS=$'Text, where\n\n$$\nx = 1\n$$\n\nwhere x is one.\n'
LISTS=$'- item one\n- item two\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n1. first\n2. second\n'
CODE=$'```python\nx = foo(a,\n        b)\n```\n'
echo "refused"
check "hard-wrapped paragraph (Write)"      Write "$N" "$WRAPPED" 2
check "hard-wrapped paragraph (Edit)"       Edit  "$N" "$WRAPPED" 2
check "math fence"                          Write "$N" "$FENCE" 2
check "math fence outside any vault"        Write "$T/plain/note.md" "$FENCE" 2
echo "allowed"
check "one line per paragraph"              Write "$N" "$ONELINE" 0
check "display maths between \$\$ lines"    Write "$N" "$DOLLARS" 0
check "lists and tables"                    Write "$N" "$LISTS" 0
check "wrapped lines inside a code fence"   Write "$N" "$CODE" 0
check "wrapped note outside any vault"      Write "$T/plain/note.md" "$WRAPPED" 0
check "non-markdown file in a vault"        Write "$T/vault/design/script.py" "$WRAPPED" 0
OUT=$(python3 -c 'import json,sys; print(json.dumps({"tool_input":{"file_path":sys.argv[1],"content":sys.argv[2]}}))' "$N" "$WRAPPED" \
      | bash "$HOOK" 2>&1 >/dev/null)
case "$OUT" in *"hard-wrap: 1"*"ONE line"*) echo "  PASS  refusal names the finding and the remedy";;
  *) echo "  FAIL  refusal text (got: $OUT)"; FAILED=1;; esac
OUT=$(python3 -c 'import json,sys; print(json.dumps({"tool_input":{"file_path":sys.argv[1],"content":sys.argv[2]}}))' "$N" "$WRAPPED" \
      | CCLAUDE_NOTE_FORMAT_MODE=observe bash "$HOOK" >/dev/null 2>&1; echo $?)
[ "$OUT" = 0 ] && echo "  PASS  observe mode allows" || { echo "  FAIL  observe mode (exit $OUT)"; FAILED=1; }
for want in "REFUSE hard-wrap" "REFUSE math-fence" "ALLOW clean" "ALLOW clean-not-in-a-vault" "observe-would-refuse"; do
  grep -q "$want" "$T/cfg/note_format_guard.log" && echo "  PASS  log has '$want'" || { echo "  FAIL  log lacks '$want'"; FAILED=1; }
done
[ "$FAILED" = 0 ] && echo "ALL PASS" || { echo "SOME FAILED"; exit 1; }
