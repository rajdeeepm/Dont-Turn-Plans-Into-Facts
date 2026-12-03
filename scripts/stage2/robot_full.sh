#!/usr/bin/env bash
# Full robot method (docs/handoff/07_FULL_ROBOT_PLAN.md): waits for a tmux session to end, serves one model, runs the
# unscored bug check, then waits for stage2/results_full/GO before the scored runs.
#   bash robot_full.sh <gpu> <port> <short> <hf model> <session to wait for> <extra vllm args>
set -uo pipefail
GPU=$1; PORT=$2; M=$3; HF=$4; WAIT=$5; XV=$6
cd /mnt/brain5/scratch/$USER/cse595_project
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 PYTHONPATH=$PWD/repo/src_full:$PWD/repo/src
while tmux has-session -t "$WAIT" 2>/dev/null; do sleep 60; done
for i in $(seq 1 30); do [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i "$GPU")" -lt 2000 ] && break; sleep 10; done
[ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i "$GPU")" -lt 2000 ] || { echo "GPU $GPU busy"; exit 1; }
ss -ltn | grep -q ":$PORT " && { echo "port $PORT busy"; exit 1; }
( cd repo && GPU=$GPU PORT=$PORT MODEL=$HF MEM=0.85 MAXSEQ=64 MAXLEN=65536 EXTRA="$XV" exec setsid bash scripts/serve_vllm.sh ) >/dev/null 2>&1 &
for i in $(seq 1 160); do curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"' && break; sleep 15; done
curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"' || { echo "server failed"; exit 1; }
go() { echo "[$(date)] START $1 $2-$3"; python3 repo/scripts/stage2/run_partnr_dialog.py --model "$HF" --short "$M" --port "$PORT" --gpus "$GPU" \
  --workers 12 --split val_mini --n "$3" --from-episode "$2" --chunk 5 --conditions "$4" --out "$PWD/stage2/$1"; echo "[$(date)] END $1"; }
go results_full_debug 350 369 raw,full,advice,evu
echo "[$(date)] DEBUG DONE $M - waiting for GO"
while [ ! -e stage2/results_full/GO ]; do sleep 60; done
C=raw,raw2,full,full2,advice,advice2,evu,evu2
go results_full 250 350 $C
go results_full_first150 0 150 $C
SRV=$(ss -ltnp 2>/dev/null | grep ":$PORT " | grep -oE "pid=[0-9]+" | head -1 | cut -d= -f2); [ -n "$SRV" ] && kill -- -"$(ps -o pgid= -p "$SRV" | tr -d " ")"
echo "[$(date)] ROBOT DONE $M"
