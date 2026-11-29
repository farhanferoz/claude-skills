#!/usr/bin/env bash
# PreToolUse (Write|Edit) -- notes guard: refuse writing a Markdown note inside an Obsidian vault (a folder holding
# .obsidian/) when the text being written has hard-wrapped prose paragraphs or ```math fences.
#
# WHY (owner, 2026-11-29, after about an hour lost on notes that read as broken in Obsidian: "How can you ensure that
# this won't ever happen again?"): Obsidian shows every single newline as a line break, so a paragraph wrapped at
# 120 columns reads as a ragged column, and it shows a ```math fence as grey code. Both were in notes handed over that
# day. The detection is lib/note_check.py, shared with note_handover_guard.sh (Stop) and the note_check.py command.
#
# Checks the text the call writes: Write's content, Edit's new_string (only the lines it writes). Fail-open on any
# parse error. Every decision is logged to $CLAUDE_CONFIG_DIR/note_format_guard.log (default ~/.claude).
# Modes: CCLAUDE_NOTE_FORMAT_MODE = enforce (default) | observe (log the would-be refusal, allow) | off.
# Test: test_note_format_guard.sh beside this file.
payload="$(cat 2>/dev/null || true)"

python3 - "$payload" "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" <<'PY'
import json
import os
import sys
import time

MODE = os.environ.get("CCLAUDE_NOTE_FORMAT_MODE", "enforce")


def log(verdict, why, path):
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    name = os.path.join(config, "note_format_guard.log")
    try:
        prev = open(name).read().splitlines()[-499:] if os.path.exists(name) else []
        line = "%s %s %s %s" % (time.strftime("%Y-%m-%dT%H:%M:%S"), verdict, why, path[:160])
        open(name, "w").write("\n".join(prev + [line]) + "\n")
    except OSError:
        pass


try:
    tool_input = json.loads(sys.argv[1]).get("tool_input", {}) or {}
except ValueError:
    sys.exit(0)
path = str(tool_input.get("file_path", ""))
text = tool_input.get("content")
if not isinstance(text, str):
    text = tool_input.get("new_string")
if MODE == "off" or not path.endswith(".md") or not isinstance(text, str):
    sys.exit(0)
sys.path.insert(0, os.path.join(sys.argv[2], "lib"))
try:
    import note_check
except ImportError:
    sys.exit(0)
if note_check.vault_root(path) is None:
    log("ALLOW", "not-in-a-vault", path)
    sys.exit(0)
found = note_check.hard_wraps(text) + note_check.math_fences(text)
if not found:
    log("ALLOW", "clean", path)
    sys.exit(0)
kinds = sorted({str(f.kind) for f in found})
if MODE == "observe":
    log("ALLOW", "observe-would-refuse " + ",".join(kinds), path)
    sys.exit(0)
log("REFUSE", ",".join(kinds), path)
sys.stderr.write(
    "Notes guard: %s is in an Obsidian vault, where every single newline shows as a line break and a ```math fence "
    "shows as code. The text has:\n%s\nWrite each paragraph as ONE line (join its lines with spaces; keep blank lines "
    "between paragraphs) and each display equation between lines holding only $$. If a line break is meant, say "
    "why and ask.\n" % (path, note_check.summarise(found)))
sys.exit(2)
PY
exit $?
