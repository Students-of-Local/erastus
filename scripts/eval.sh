#!/usr/bin/env bash
# Run the tax eval ladder for one or more Ollama models and print the pass-rate table.
#   scripts/eval.sh [variants] [models...]
#   scripts/eval.sh "baseline v0 v1 v2" hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M
# Results append to evals/runs/<model>__<variant>.jsonl (finished cases are skipped on rerun).
set -euo pipefail
cd "$(dirname "$0")/.."
VARIANTS=${1:-"baseline v0 v1 v2"}; shift || true
MODELS=("$@")
[ ${#MODELS[@]} -gt 0 ] || MODELS=(hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M hf.co/LiquidAI/LFM2.5-8B-A1B-GGUF:Q4_K_M hf.co/LiquidAI/LFM2.5-24B-A2B-GGUF:Q4_K_M)
for m in "${MODELS[@]}"; do
  for v in $VARIANTS; do
    echo "== $m $v"
    .venv/bin/python evals/harness/run.py --model "$m" --variant "$v" ${CASES:+--cases "$CASES"}
  done
done
.venv/bin/python evals/harness/report.py
