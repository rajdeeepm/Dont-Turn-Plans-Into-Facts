#!/usr/bin/env bash
# Second robot worker on a free GPU: bash robot_full_rep.sh <gpu> <port> <short> <hf model> <extra vllm args>
set -uo pipefail
GPU=$1; PORT=$2; M=$3; HF=$4; XV=$5
cd /mnt/brain5/scratch/$USER/cse595_project
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 PYTHONPATH=$PWD/repo/src_full:$PWD/repo/src
[ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i "$GPU")" -lt 2000 ] || { echo "GPU $GPU busy"; exit 1; }
ss -ltn | grep -q ":$PORT " && { echo "port $PORT busy"; exit 1; }
( cd repo && GPU=$GPU PORT=$PORT MODEL=$HF MEM=0.85 MAXSEQ=64 MAXLEN=65536 EXTRA="$XV" exec setsid bash scripts/serve_vllm.sh ) >/dev/null 2>&1 &
for i in $(seq 1 160); do curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"' && break; sleep 15; done
curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"' || { echo "server failed"; exit 1; }
echo "[$(date)] START REP $M"
python3 repo/scripts/stage2/robot_full_rep.py "$GPU" "$PORT" "$M" "$HF"
SRV=$(ss -ltnp 2>/dev/null | grep ":$PORT " | grep -oE "pid=[0-9]+" | head -1 | cut -d= -f2); [ -n "$SRV" ] && kill -- -"$(ps -o pgid= -p "$SRV" | tr -d " ")"
echo "[$(date)] REP FINISHED $M"
