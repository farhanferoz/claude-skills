#!/usr/bin/env bash
# Build a plan's shareable PDF with the research-report route (template, table filters), the sharing filter, and
# the plan checks, which stop the build on every rule a script can decide (references/plan-rules.md).
# Usage: build_plan.sh PLAN.md OUT.pdf [ATTACHED_FILE_NAME ...]
# Settings: plan.config.yaml beside the plan when present (assets/plan.config.example.yaml shows every key).
# Also writes <plan dir>/.plan_review/<plan stem>.numbers.md: every number with its sentence, for the cold read.
set -euo pipefail
[ $# -ge 2 ] || { echo "usage: build_plan.sh PLAN.md OUT.pdf [ATTACHED_FILE_NAME ...]" >&2; exit 2; }
skill="$(cd "$(dirname "$0")/.." && pwd)"
report_assets="$skill/../research-report/assets"  # reused, not copied: the same look as every research report
plan="$(realpath "$1")"; out="$(realpath -m "$2")"; shift 2
dir="$(dirname "$plan")"; stem="$(basename "$plan" .md)"
review="$dir/.plan_review"; mkdir -p "$review"
meta=(-M "numbers-out=$review/$stem.numbers.md")
for name in "$@"; do meta+=(-M "attached=$name"); done
if [ -f "$dir/plan.config.yaml" ]; then
  meta+=(--metadata-file "$dir/plan.config.yaml"); echo "build_plan: settings from $dir/plan.config.yaml" >&2
else
  echo "build_plan: no plan.config.yaml beside the plan; defaults only (no who list, no banned phrases)" >&2
fi
cd "$dir"  # relative figures resolve from the plan's own folder
pandoc "$plan" -o "$out" --from markdown-implicit_figures --pdf-engine=pdflatex -V fontsize=10pt -V colorlinks=true \
  --lua-filter "$report_assets/share_note.lua" --lua-filter "$skill/assets/plan_check.lua" "${meta[@]}" \
  --lua-filter "$report_assets/auto_table_widths.lua" --lua-filter "$report_assets/caption_below.lua" \
  -H "$report_assets/book_chapter.tex"
echo "build_plan: wrote $out ($(pdfinfo "$out" 2>/dev/null | awk '/^Pages/ {print $2}') pages)" >&2
