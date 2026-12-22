#!/usr/bin/env bash
# PostToolUse / PostToolUseFailure (Bash), PreToolUse (WebSearch|WebFetch): the same outside error
# twice means "look it up", not "retry".
#
# Why (StratSense, 2026-12-08): Azure refused a cache server with `(CacheCapacityUnavailable) ...
# Try an alternate SKU or region.` for ~90 minutes of scripted retries and worker loops; the error
# named the fix and one web search confirmed it. Owner: "you actually could have done a web search
# ... What is the fault in our process? Is it across all the projects?" Rule: ~/.claude/CLAUDE.md
# "No guessing" (search the exact code after the second identical error from an outside service).
#
# What it does: after a Bash call, reads the call's output (tool_response stdout/stderr, or the
# failure payload's `error` text) and finds error codes (lib/repeat_error.py). Once a code has been
# seen REPEAT_ERROR_THRESHOLD times (default 2, counting repeats inside one output, e.g. a retry
# loop) with no WebSearch/WebFetch since, it tells Claude (exit 2: stderr goes to Claude; the tool
# has already run, nothing is undone) to search the exact code and read the error's own advice
# before anything that repeats the call. A WebSearch or WebFetch call clears the session's codes.
# Every decision is logged, allows included: ${REPEAT_ERROR_LOG:-<config dir>/repeat_error_guard.log}
# Self-test: bash ~/.claude/hooks/repeat_error_guard.selftest.sh

input="$(cat 2>/dev/null)" || exit 0
[ -z "$input" ] && exit 0
log="${REPEAT_ERROR_LOG:-${CLAUDE_CONFIG_DIR:-$HOME/.claude}/repeat_error_guard.log}"

verdict="$(HOOK_LIB="$(dirname "${BASH_SOURCE[0]}")/lib" python3 -I -c "$(cat <<'PY'
import json, os, sys
sys.path.insert(0, os.environ["HOOK_LIB"])
from repeat_error import Settings, Tracker, signatures, suggestion

try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
event = d.get("hook_event_name", "")
tool = d.get("tool_name", "")
session = f'{d.get("session_id", "")}-{d.get("agent_id", "")}'
tracker = Tracker(Settings.from_env(), session)

def out(decision, detail, message=""):
    print(json.dumps({"decision": decision, "detail": detail, "message": message}))
    sys.exit(0)

if tool in ("WebSearch", "WebFetch"):
    cleared = tracker.clear()
    if cleared:
        out("reset", {"tool": tool, "cleared": cleared})
    sys.exit(0)
if tool != "Bash":
    sys.exit(0)

resp = d.get("tool_response") or {}
text = "\n".join(str(x) for x in (resp.get("stdout"), resp.get("stderr"), d.get("error")) if x)
found = signatures(text)
if not found:
    sys.exit(0)
due = tracker.record(found)
detail = {"event": event, "found": found, "due": due}
if not due:
    out("allow", detail)
lines = []
for sig in due:
    advice = suggestion(text, sig)
    lines.append(f"  {sig.split(':', 1)[1]}  (seen {tracker.count(sig)} times this session)"
                 + (f"\n    the error itself says: \"{advice}\"" if advice else ""))
out("remind", detail, "\n".join(lines))
PY
)" <<<"$input" 2>/dev/null)"
[ -z "$verdict" ] && exit 0
decision="$(printf '%s' "$verdict" | jq -r .decision 2>/dev/null)"
printf '{"time":"%s","decision":"%s","detail":%s}\n' "$(date -Is)" "$decision" \
  "$(printf '%s' "$verdict" | jq -c .detail 2>/dev/null || echo null)" >> "$log" 2>/dev/null || true
[ "$decision" = remind ] || exit 0

cat >&2 <<MSG
REPEATED OUTSIDE ERROR: the same error came back. Look it up before running anything that repeats this call.
$(printf '%s' "$verdict" | jq -r .message)

Do now: WebSearch the exact code (with the service and region or version), and act on the error's own
advice if it names an alternative (another region, size, version or flag). Only retry after that, and
say in the reply what the search found. No retry loop on this error until then.
If this error is expected here (a test that checks it), say so and carry on.
MSG
exit 2
