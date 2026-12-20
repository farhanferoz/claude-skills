#!/usr/bin/env bash
# Self-test of agent_dispatch_guard.sh's reader scope: a reader is sent only to what is new (owner, 2026-12-20).
# Run: bash plugins/guards/hooks/agent_dispatch_guard.selftest.sh   (about a second)
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export CLAUDE_CONFIG_DIR; CLAUDE_CONFIG_DIR="$(mktemp -d)"; trap 'rm -rf "$CLAUDE_CONFIG_DIR"' EXIT
fail=0
check() { # name, wanted exit code, tool, text
  python3 -c 'import json,sys; t,x=sys.argv[1:]; i={"subagent_type":"adjudicator","model":"opus","name":"r","description":"d","prompt":x} if t=="Agent" else {"to":"reader","message":x}; print(json.dumps({"tool_name":t,"tool_input":i}))' "$3" "$4" \
    | bash "$here/agent_dispatch_guard.sh" >/dev/null 2>"$CLAUDE_CONFIG_DIR/err"; got=$?
  if [ "$got" = "$2" ]; then echo "ok   $1"; else echo "FAIL $1: exit $got, wanted $2: $(head -c 200 "$CLAUDE_CONFIG_DIR/err")"; fail=1; fi
}
why='INLINE-VS-DISPATCH: needs an independent reader because the author cannot read it cold'
check "the whole-page read of 20 December is refused" 2 Agent "$why, and the publish step refuses a page without a report on its final version.
Read the whole demo page."
check "a scope with nothing named is refused" 2 Agent "$why
READ SCOPE: new or changed: ; left out, already read or accepted: alone"
check "a scope without what is left out is refused" 2 Agent "$why
READ SCOPE: new or changed: noise, overlap"
check "a re-read by message needs the scope too" 2 SendMessage "$why. Read the page again."
check "a read of the new sections passes" 0 Agent "$why
READ SCOPE: new or changed: noise, overlap; left out, already read or accepted: alone to result"
check "a first read passes" 0 Agent "$why
READ SCOPE: new or changed: the whole note; left out, already read or accepted: none: first read"
check "work for another model needs no scope" 0 Agent "INLINE-VS-DISPATCH: must run on another model because the commit guard says so. Commit the page."
grep -q '\[independent-reader\]' "$CLAUDE_CONFIG_DIR/agent_dispatch_guard.log" && grep -q '\[reader-scope\]' "$CLAUDE_CONFIG_DIR/agent_dispatch_guard.log" \
  && echo "ok   passes and refusals are logged" || { echo "FAIL the log misses a pass or a refusal"; fail=1; }
exit $fail
