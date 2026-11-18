#!/usr/bin/env bash
# Download panel model weights to scratch, one at a time at idle IO priority (heavy NFS writes
# coincided with both dl23 crashes, so never run this in parallel with itself).
#   bash scripts/prefetch_models.sh qwen25_7b qwen3_8b ...
set -uo pipefail
ROOT=${ROOT:-/mnt/brain5/scratch/$USER/cse595_project}
cd "$ROOT/repo"
export HF_HOME="$ROOT/hf" HF_HUB_ENABLE_HF_TRANSFER=0
for short in "$@"; do
  hf=$(../.venv/bin/python -c "from p2f.llm.backend import MODELS; print(MODELS['$short'][0])")
  echo "[$(date)] fetch $hf"
  ionice -c3 nice -n 19 ../.venv/bin/hf download "$hf" --exclude "*.pth" --exclude "original/*" --exclude "*.gguf" > /dev/null 2>&1 \
    && echo "[$(date)] ok $hf" || echo "[$(date)] FAILED $hf (gated or network)"
done
echo "[$(date)] PREFETCH DONE"
