#!/usr/bin/env bash
# Self-test for repeat_error_guard.sh: real payload shapes, assert the exit status (0 = quiet, 2 = the
# reminder reached Claude). Each case uses its own session so counts do not leak between cases.
# Run: bash repeat_error_guard.selftest.sh
set -u
HOOK="${HOOKS_DIR:-$(dirname "$(readlink -f "$0")")}/repeat_error_guard.sh"
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
export CLAUDE_CONFIG_DIR="$WORK" REPEAT_ERROR_STATE_DIR="$WORK/state"
PASS=0; FAIL=0

# The 2026-12-08 incident, verbatim apart from the ids (which differ per attempt, as they did).
az_cap() { printf 'ERROR: (CacheCapacityUnavailable) Balanced_B0 is not currently available in North Europe due to insufficient capacity. Try an alternate SKU or region. CorrelationID=%s\nCode: CacheCapacityUnavailable\nMessage: Balanced_B0 is not currently available in North Europe due to insufficient capacity. Try an alternate SKU or region. CorrelationID=%s RequestID=%s\n' "$1" "$1" "$2"; }
AWS_ERR='An error occurred (ThrottlingException) when calling the DescribeTasks operation (reached max retries: 4): Rate exceeded'

ok() { PASS=$((PASS+1)); printf '  ok    %s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL  %s\n' "$1"; cat "$WORK/out"; }
# run <expected_exit> <description> <session> <event> <stdout> [error-text]
run() {
  local payload
  payload=$(python3 -c 'import json,sys
e,s,o,err=sys.argv[1:5]
d={"hook_event_name":e,"session_id":s,"tool_name":"Bash","tool_input":{"command":"az redisenterprise create ..."}}
if e=="PostToolUse": d["tool_response"]={"stdout":o,"stderr":""}
else: d["error"]=err
print(json.dumps(d))' "$4" "$3" "$5" "${6:-}")
  printf '%s' "$payload" | bash "$HOOK" > "$WORK/out" 2>&1
  local got=$?
  if [ "$got" -eq "$1" ]; then ok "$2"; else bad "$2 (wanted $1, got $got)"; fi
}
search() { printf '{"hook_event_name":"PreToolUse","session_id":"%s","tool_name":"%s","tool_input":{"query":"x"}}' "$1" "${2:-WebSearch}" | bash "$HOOK" > "$WORK/out" 2>&1; }

run 0 "one Azure capacity error: quiet" s1 PostToolUse "$(az_cap aaa111 r1)"
run 2 "the same error again, new correlation id: reminder" s1 PostToolUse "$(az_cap bbb222 r2)"
grep -q 'Try an alternate SKU or region' "$WORK/out" && ok "reminder quotes the error's own advice" || bad "advice not quoted"
grep -q 'CacheCapacityUnavailable' "$WORK/out" && ok "reminder names the code" || bad "code not named"
run 2 "six failures inside one retry loop's output: reminder at once" s2 PostToolUse "$(for i in 1 2 3 4 5 6; do az_cap c$i r$i; done)"
run 0 "a single failure counts once, not twice (ERROR line + Code line)" s3 PostToolUse "$(az_cap ddd r4)"
run 2 "the repeat arrives as a failed call (PostToolUseFailure error text)" s3 PostToolUseFailure "" "Exit code 1
$(az_cap eee r5)"
run 0 "two calls in ONE command with the same client error count once (2026-12-08 NoRegion)" s13 PostToolUse "aws: [ERROR]: An error occurred (NoRegion): You must specify a region.
aws: [ERROR]: An error occurred (NoRegion): You must specify a region."
run 0 "one AWS error: quiet" s4 PostToolUse "$AWS_ERR"
run 2 "AWS error repeated: reminder" s4 PostToolUse "$AWS_ERR"
run 0 "two different codes once each: quiet" s5 PostToolUse "$(az_cap f r6)
$AWS_ERR"
run 0 "ordinary output: quiet" s6 PostToolUse "provisioningState Succeeded"
run 0 "ordinary output again: quiet" s6 PostToolUse "provisioningState Succeeded"
search s7; run 0 "first error after nothing" s7 PostToolUse "$(az_cap g r7)"
search s7; run 0 "after a WebSearch the count restarts" s7 PostToolUse "$(az_cap h r8)"
run 2 "...and a further repeat reminds again" s7 PostToolUse "$(az_cap i r9)"
search s7 WebFetch; run 0 "WebFetch also clears" s7 PostToolUse "$(az_cap j r10)"
run 0 "another session is counted apart" s8 PostToolUse "$(az_cap k r11)"
REPEAT_ERROR_THRESHOLD=3 run 0 "threshold is a setting: 2 of 3 is quiet" s9 PostToolUse "$(az_cap l r12; az_cap m r13)"
run 0 "a local Python traceback repeated is NOT counted (debugging, not an outside error)" s10 PostToolUse "$(printf 'Traceback (most recent call last):\n  File "x.py", line 1\nKeyError: 1\n'; printf 'Traceback (most recent call last):\n  File "x.py", line 1\nKeyError: 1\n')"
run 0 "a local server's HTTP 500 twice is NOT counted" s12 PostToolUse "HTTP/1.1 500 Internal Server Error
HTTP/1.1 500 Internal Server Error"
run 0 "a JSON error body once" s11 PostToolUse '{"error": {"code": "InvalidAuthenticationTokenTenant", "message": "x"}}'
run 2 "the JSON error body again in a later call" s11 PostToolUse '{"error": {"code": "InvalidAuthenticationTokenTenant", "message": "y"}}'

grep -q '"decision":"allow"' "$WORK/repeat_error_guard.log" && ok "allow decisions are logged" || bad "no allow line in the log"
grep -q '"decision":"reset"' "$WORK/repeat_error_guard.log" && ok "resets are logged" || bad "no reset line in the log"
echo "PASS=$PASS FAIL=$FAIL"; [ "$FAIL" -eq 0 ]
