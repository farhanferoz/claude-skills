#!/usr/bin/env bash
# A plain git pre-push hook for shared_code_check.py: checks every commit that the push sends. A repository that uses pre-commit or prek calls the script from its own config.
# Install: a line in the repository's pre-push hook, `"$HOME/.claude/scripts/shared_code_pre_push.sh" || exit 1`, which reads git's list of refs from standard input.
# A machine without the script lets the push through and says so.
set -uo pipefail
check="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/shared_code_check.py"
if [ ! -f "$check" ]; then
    echo "shared-code check: passed, shared_code_check.py is not on this machine." >&2
    exit 0
fi
status=0
while read -r _local_ref local_sha _remote_ref _remote_sha; do
    case "$local_sha" in *[!0]*) ;; *) continue ;; esac # all zeros: a branch is deleted, nothing is sent
    PRE_COMMIT_TO_REF="$local_sha" python3 "$check" >&2 || status=1
done
exit "$status"
