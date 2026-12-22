#!/usr/bin/env bash
# PreToolUse (Write|Edit) -- notes guard: refuse writing a ```math fence into ANY Markdown file, and hard-wrapped prose
# paragraphs into a Markdown note inside an Obsidian vault (a folder holding .obsidian/).
#
# WHY (owner, 2026-11-29, after about an hour lost on notes that read as broken in Obsidian: "How can you ensure that
# this won't ever happen again?"): Obsidian shows every single newline as a line break, so a paragraph wrapped at
# 120 columns reads as a ragged column, and it shows a ```math fence as grey code. Both were in notes handed over that
# day. The detection is lib/note_check.py, shared with note_handover_guard.sh (Stop) and the note_check.py command.
# 2026-11-30 (owner: "maths messed up is a recurring problem. We have solved it many times before. Why do we have to
# solve it again and again?"): the fence rule covered vault notes only, so a team report in a GitHub repo
# kept ```math, and the owner's Markdown viewer showed every equation as code. $$ blocks
# render on GitHub, in Obsidian, in the owner's viewer and in pandoc, so the fence is refused in every .md file; the
# hard-wrap rule stays vault-only (a repository's Markdown may wrap its lines).
#
# Checks the text the call writes: Write's content, Edit's new_string (only the lines it writes). Fail-open on any
# parse error. Every decision is logged to $CLAUDE_CONFIG_DIR/note_format_guard.log (default ~/.claude).
# Modes: CCLAUDE_NOTE_FORMAT_MODE = enforce (default) | observe (log the would-be refusal, allow) | off.
# Test: test_note_format_guard.sh beside this file.
payload="$(cat 2>/dev/null || true)"

python3 -I - "$payload" "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" <<'PY'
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
in_vault = note_check.vault_root(path) is not None
found = (note_check.hard_wraps(text) if in_vault else []) + note_check.math_fences(text)
if not found:
    log("ALLOW", "clean" if in_vault else "clean-not-in-a-vault", path)
    sys.exit(0)
kinds = sorted({str(f.kind) for f in found})
if MODE == "observe":
    log("ALLOW", "observe-would-refuse " + ",".join(kinds), path)
    sys.exit(0)
log("REFUSE", ",".join(kinds), path)
where = ("is in an Obsidian vault, where every single newline shows as a line break and" if in_vault
         else "is Markdown the owner may open in Obsidian or a viewer, where")
sys.stderr.write(
    "Notes guard: %s %s a ```math fence shows as code ($$ renders everywhere, GitHub included). The text has:\n%s\n"
    "Write each display equation between lines holding only $$%s. If this block is wrong, say why and ask.\n"
    % (path, where, note_check.summarise(found),
       "; and each paragraph as ONE line (join its lines with spaces; keep blank lines between paragraphs)"
       if in_vault else ""))
sys.exit(2)
PY
exit $?
