#!/usr/bin/env bash
# The recorded eval run on a CPU-only host: cheap variants on every case, tool loops on a fixed subset.
#   scripts/eval-plan.sh [out_dir]
# Order: v3, v2 and baseline for each model on all cases, then v4, v1 and v0 on SUBSET. Resumable.
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${1:-evals/runs/full}
read -ra MODELS <<<"${MODELS:-hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M hf.co/LiquidAI/LFM2.5-8B-A1B-GGUF:Q4_K_M hf.co/LiquidAI/LFM2.5-24B-A2B-GGUF:Q4_K_M}"
SUBSET=${SUBSET:-single-w2-low,hoh-2-children,mfj-two-earners-1-child,schedc-profit-freelancer,itemized-single-salt-cap,unemployment-1099g,refused-ssa1099,pa-sp-partial}
step=0; total=$(( ${#MODELS[@]} * 6 ))
for m in "${MODELS[@]}"; do
  for v in v3 v2 baseline; do
    step=$((step + 1)); echo "== step $step/$total $m $v all"
    .venv/bin/python evals/harness/run.py --model "$m" --variant "$v" --cases evals/tax/cases --out "$OUT"
    [ $? -eq 3 ] && { echo "== stopped: model server unreachable; rerun to resume"; exit 3; }
  done
done
for m in "${MODELS[@]}"; do
  for v in v4 v1 v0; do
    step=$((step + 1)); echo "== step $step/$total $m $v subset"
    .venv/bin/python evals/harness/run.py --model "$m" --variant "$v" --cases evals/tax/cases --only "$SUBSET" --out "$OUT"
    [ $? -eq 3 ] && { echo "== stopped: model server unreachable; rerun to resume"; exit 3; }
  done
done
.venv/bin/python evals/harness/report.py "$OUT"
echo "== done"
