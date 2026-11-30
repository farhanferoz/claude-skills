#!/usr/bin/env bash
# Self-test for the plan checks: each fixture is one real review comment from the round that built this skill
# (references/plan-rules.md), and must be refused by its own rule; a clean plan must pass and get its numbers listed.
# Runs the real filters through pandoc to Markdown (no LaTeX), so it takes seconds. Run: bash scripts/selftest.sh
set -uo pipefail
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
CHECK="${PLAN_CHECK:-$SKILL/assets/plan_check.lua}"  # a mutated copy can be passed in to see a rule go red
SHARE="$SKILL/../research-report/assets/share_note.lua"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
fail=0

cat > "$TMP/config.yaml" <<'EOF'
plan-check:
  who: [Ann, Ben, both]
  banned:
    our GPU: the named machine
EOF

# The skeleton every fixture shares; a fixture adds one defect to it.
skeleton() {
  cat <<'EOF'
# A plan

## Words used

| Term | Meaning |
|---|---|
| Toy system | a ring of 40 sites, drawn in [Figure 1](https://example.org/report#setups) |

![Status](status.png)

**Figure 1.** What exists for each model.

## What we have learned

1. The stepping models keep the structure on every system ([Figure 3](https://example.org/report#realism)).
2. No remedy works everywhere.

## Plan at a glance

| | Work | Who | Cost | Waits on |
|---|---|---|---|---|
| A1 | Train the 64x64 models | Ann | 58 GPU-hours | B1 |
| B1 | Score the three trained models | Ben | 12 GPU-hours | nothing |

The direct model is 10.82 times the simulator's fine-scale spread.

## Decisions

- **Decision 1.** Size of the first set.

## Ideas from the literature

| Idea | Verdict |
|---|---|
| Pushforward | **Not general**: helps the ring only |

## Internal sources

- [a local file](../../private/notes.md) and /home/someone/x.py
EOF
}

run() {  # run FILE -> sets out/err/code
  err="$(pandoc "$1" -t markdown --lua-filter "$SHARE" --lua-filter "$CHECK" --metadata-file "$TMP/config.yaml" \
    -M "numbers-out=$TMP/numbers.md" 2>&1 >/dev/null)"; code=$?
}

expect_refused() {  # expect_refused RULE NAME SED-EXPRESSION-OR-APPEND
  local rule="$1" name="$2" file="$TMP/$2.md"
  skeleton > "$file"
  eval "$3"
  run "$file"
  if [ "$code" -ne 0 ] && grep -qF "[$rule]" <<<"$err"; then
    echo "ok: refused $name ($rule)"
  else
    echo "FAIL: $name was not refused by [$rule]"; echo "$err" | tail -3; fail=1
  fi
}

skeleton > "$TMP/clean.md"
run "$TMP/clean.md"
if [ "$code" -eq 0 ] && grep -q "all rules passed" <<<"$err" && grep -q "10.82 times" "$TMP/numbers.md"; then
  echo "ok: the clean plan passes and its numbers are listed"
else
  echo "FAIL: the clean plan was refused or its numbers were not listed"; echo "$err" | tail -5; fail=1
fi

expect_refused multiple-in-cell multiple \
  "sed -i 's/| \*\*Not general\*\*: helps the ring only |/| SW still 59× the truth |/' \"\$file\""
expect_refused glyph glyph "sed -i 's/| \*\*Not general\*\*: helps the ring only |/| ✓ \/ ✗ |/' \"\$file\""
expect_refused symbol-cell symbols "sed -i 's/| \*\*Not general\*\*: helps the ring only |/| + \/ - |/' \"\$file\""
expect_refused blank-first-cell blank \
  "sed -i 's/^| Pushforward | \*\*Not general\*\*: helps the ring only |/&\n|  | **Mixed**: hurts the ring |/' \"\$file\""
expect_refused verdict caveat \
  "sed -i 's/\*\*Not general\*\*: helps the ring only/**Works**: better CRPS on one system only/' \"\$file\""
expect_refused who who "sed -i 's/| Ben | 12 GPU-hours/| Ben, Sam | 12 GPU-hours/' \"\$file\""
expect_refused undefined-id undefined-id \
  "sed -i 's/^2. No remedy works everywhere./2. No remedy works everywhere, as N3 showed./' \"\$file\""
expect_refused unlinked-reference unlinked \
  "sed -i 's/^2. No remedy works everywhere./2. No remedy works everywhere, as Figure 5 shows./' \"\$file\""
expect_refused banned-phrase banned "sed -i 's/Train the 64x64 models/Train the 64x64 models on our GPU/' \"\$file\""
# A banned phrase is matched as whole words: "four GPUs" holds "our GPU" inside a word and must pass (30 Nov: the
# latent plan's "4 GH200s" had to be written round this false refusal).
skeleton > "$TMP/whole_word.md"; sed -i 's/Train the 64x64 models/Train the 64x64 models on four GPUs/' "$TMP/whole_word.md"
run "$TMP/whole_word.md"
if [ "$code" -eq 0 ]; then echo "ok: a banned phrase inside a longer word passes"
else echo "FAIL: 'four GPUs' was refused as the banned 'our GPU'"; echo "$err" | tail -2; fail=1; fi
expect_refused sections sections "sed -i 's/^## Plan at a glance/## Running and next/' \"\$file\""
expect_refused lessons lessons \
  "sed -i 's/^2. No remedy works everywhere./2. b.\n3. c.\n4. d.\n5. e.\n6. f.\n7. g./' \"\$file\""

# The sharing filter runs first: a private path outside the internal section still stops the build.
skeleton > "$TMP/private.md"; sed -i 's/^## Decisions/See \/home\/someone\/notes.md.\n\n## Decisions/' "$TMP/private.md"
run "$TMP/private.md"
if [ "$code" -ne 0 ] && grep -q "private path" <<<"$err"; then echo "ok: a private path in the body is refused"
else echo "FAIL: a private path in the body was not refused"; fail=1; fi

[ "$fail" -eq 0 ] && { echo "SELFTEST: pass"; exit 0; } || { echo "SELFTEST: FAIL"; exit 1; }
