#!/usr/bin/env bash
# Exercises clutter_guard.sh's notes-organisation rules. Each case asserts the
# exit code. The fixture tree lives under $HOME, not /tmp, because the guard
# deliberately allows every /tmp and scratchpad path before it checks notes.
#   bash ~/.claude/hooks/test_clutter_guard_notes.sh          # expect all PASS
#   CCLAUDE_CLUTTER_MODE=off bash ~/.claude/hooks/test_clutter_guard_notes.sh
#                                                              # expect the blocks to FAIL
set -u
HOOK="$(dirname "$(readlink -f "$0")")/clutter_guard.sh"
T=$(mktemp -d "$HOME/.cache/clutter-guard-fixture.XXXXXX")
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/cfg"
export CLAUDE_CONFIG_DIR="$T/cfg"   # the guard's decision log goes here, not to the real one

R="$T/repo"
mkdir -p "$R/notes/design/rollout_model_change" "$R/notes/research/investigation" "$R/src/pkg" \
         "$R/notes/design/rollouts/four_rollout_models_on_lorenz96_and_ring/artefacts"
echo '{}' > "$R/notes/design/rollouts/four_rollout_models_on_lorenz96_and_ring/study.json"
echo legacy > "$R/notes/design/rollout_model_change/results_task14_w4s.md"
S="$R/notes/design/rollouts/four_rollout_models_on_lorenz96_and_ring"

# Ongoing-document rule fixtures: one study per way start_here can be (un)usable.
O="$R/notes/design/ongoing_cases"
mkdir -p "$O/has_map/artefacts" "$O/has_map/sub_study" "$O/empty_start" "$O/no_start" "$O/missing_file" "$O/self_start"
echo x > "$O/has_map/topic_map.md"
echo '{"start_here": "topic_map.md"}' > "$O/has_map/study.json"
echo '{"start_here": "self_summary.md"}' > "$O/self_start/study.json"   # names a file not yet written
echo '{"start_here": ""}' > "$O/empty_start/study.json"
echo '{}' > "$O/no_start/study.json"
echo '{"start_here": "gone.md"}' > "$O/missing_file/study.json"
echo '{}' > "$O/has_map/sub_study/study.json"      # nearest study.json shadows the parent's
echo x > "$O/has_map/existing_summary.md"

run() { printf '{"tool_input":{"file_path":"%s"}}' "$1" | bash "$HOOK" >/dev/null 2>&1; echo $?; }
FAILED=0
check() {
  got=$(run "$2")
  if [ "$got" = "$3" ]; then echo "  PASS  $1 (exit $got)"; else echo "  FAIL  $1 (expected $3, got $got)"; FAILED=1; fi
}

echo "structure"
check "loose file at notes/design root"            "$R/notes/design/new_plan.md" 2
check "README at notes/design root is allowed"     "$R/notes/design/README.md" 0
check "loose file in a programme folder"           "$R/notes/design/rollouts/summary.md" 2
check "loose file in a legacy folder"              "$R/notes/design/rollout_model_change/summary_of_models.md" 2
check "study folder without study.json"            "$R/notes/design/rollouts/anchor_points_vs_autoregressive/results.md" 2
check "study.json itself is allowed"               "$R/notes/design/rollouts/anchor_points_vs_autoregressive/study.json" 0
check "content in a study with study.json"         "$S/rollout_trained_model_from_scratch.md" 0
check "artefact in a study with study.json"        "$S/artefacts/error_by_lead.csv" 0
echo "names"
check "task number in a new note"                  "$S/results_task14.md" 2
check "work-item code in a new note"               "$S/results_w4s.md" 2
check "decision id in a new note"                  "$S/followup_d165.md" 2
check "task code in a new research note"           "$R/notes/research/investigation/T5_9_readout.md" 2
check "item code in a new artefact"                "$S/artefacts/a4_2_scores.csv" 2
check "arm label in a new note"                    "$S/arm_b_recipe.md" 2
check "new study folder with a code"               "$R/notes/design/rollouts/task14/study.json" 2
check "new study folder with a weekend date"       "$R/notes/design/rollouts/weekend_2026-09-05/study.json" 2
check "new study folder with a date only"          "$R/notes/design/rollouts/rollouts_2026-09-15/study.json" 2
echo "allowed"
check "overwrite of an existing legacy file"       "$R/notes/design/rollout_model_change/results_task14_w4s.md" 0
check "code names outside notes/ are not policed"  "$R/src/pkg/task14_cells.py" 0
check "descriptive name with system tags (gs64)"   "$S/gs64_and_ad64_error_comparison.md" 0
check "descriptive name with lorenz96 / e2e"       "$S/lorenz96_e2e_check.md" 0
check "dated file name is allowed"                 "$S/summary_2026-09-15.md" 0

echo "ongoing document (one per folder)"
check "second ongoing doc: _summary_ beside a start_here"   "$O/has_map/results_summary_2026-11-29.md" 2
check "second ongoing doc: recommendations"                 "$O/has_map/topic-recommendations.md" 2
check "second ongoing doc in a sub-folder of the study"     "$O/has_map/artefacts/overview.md" 2
check "start_here empty"                                    "$O/empty_start/results_summary.md" 0
check "start_here key absent"                               "$O/no_start/results_summary.md" 0
check "start_here names a missing file"                     "$O/missing_file/results_summary.md" 0
check "writing the file start_here names (not yet written)"  "$O/self_start/self_summary.md" 0
check "sub-study's own study.json shadows the parent's"     "$O/has_map/sub_study/results_summary.md" 0
check "read_ note with an ongoing word"                     "$O/has_map/read_summary_of_runs.md" 0
check "brief_ note with an ongoing word"                    "$O/has_map/brief_review_notes.md" 0
check "design_check note with an ongoing word"              "$O/has_map/design_check_plan.md" 0
check "ongoing word as part of another word (planet)"       "$O/has_map/planet_scores.md" 0
check "non-.md file with an ongoing word"                   "$O/has_map/results_summary.py" 0
check "overwrite of an existing _summary_ file"             "$O/has_map/existing_summary.md" 0
check "ongoing doc outside any study.json"                  "$R/notes/research/investigation/plan_of_work.md" 0
OUT=$(printf '{"tool_input":{"file_path":"%s"}}' "$O/has_map/results_summary.md" | CCLAUDE_CLUTTER_MODE=observe bash "$HOOK" 2>&1 >/dev/null; echo "exit $?")
case "$OUT" in *"exit 0") echo "  PASS  observe mode names it but does not block (exit 0)";; *) echo "  FAIL  observe mode (got: $OUT)"; FAILED=1;; esac
OUT=$(printf '{"tool_input":{"file_path":"%s"}}' "$O/has_map/results_summary.md" | bash "$HOOK" 2>&1 >/dev/null)
case "$OUT" in *"$O/has_map/topic_map.md"*"extend it"*"read_, brief_"*) echo "  PASS  refusal names the ongoing document and the remedy";; *) echo "  FAIL  refusal message (got: $OUT)"; FAILED=1;; esac
for want in "BLOCK-ONGOING-DOC" "ALLOW-ONGOING-DOC no-start-here" "ALLOW-ONGOING-DOC start-here-missing" "ALLOW-ONGOING-DOC exempt-prefix"; do
  grep -q "$want" "$T/cfg/clutter_guard.log" && echo "  PASS  log has '$want'" || { echo "  FAIL  log lacks '$want'"; FAILED=1; }
done

[ "$FAILED" = 0 ] && echo "ALL PASS" || { echo "SOME FAILED"; exit 1; }
