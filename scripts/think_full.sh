#!/usr/bin/env bash
# Thinking-on test (docs/handoff/06_THINKING_TEST_PLAN.md): one GPU, one model, one seed. Resumable.
#   bash scripts/think_full.sh <gpu> <port> <short> <hf model> <seed> <extra vllm args>
set -uo pipefail
GPU=$1; PORT=$2; M=$3; HF=$4; SEED=$5; XV=$6
ROOT=/mnt/brain5/scratch/$USER/cse595_project
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6
[ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i "$GPU")" -lt 2000 ] || { echo "GPU $GPU busy"; exit 1; }
ss -ltn | grep -q ":$PORT " && { echo "port $PORT busy"; exit 1; }
cd "$ROOT/repo"
GPU=$GPU PORT=$PORT MODEL=$HF MEM=0.88 MAXSEQ=256 MAXLEN=12288 EXTRA="$XV" setsid bash scripts/serve_vllm.sh >/dev/null 2>&1 &
SRV=$!
for i in $(seq 1 120); do curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"' && break; kill -0 $SRV 2>/dev/null || { echo "server died"; exit 1; }; sleep 15; done
run() { echo "[$(date)] START $1"; ../.venv/bin/python scripts/run_experiment.py --model "$M" --base-url "http://127.0.0.1:$PORT/v1" \
  --out ../outputs --cache ../cache --workers 128 --mode rollouts --split test --thinking --seed "$SEED" --tag full --cache-tag "full" \
  --conditions "$1"; echo "[$(date)] END $1 (exit $?)"; }
A=raw_history,ours_notype_guided,ours,evu_prompt,speech_act_prompt
B=tagged_memory,coop_rules_prompt,ours_notype
run $A; run $A; run $B; run $B   # each job twice: the second pass only retries failed episodes
kill -- -$SRV 2>/dev/null
echo "[$(date)] ALL DONE $M seed $SEED"
