#!/usr/bin/env bash
# Roadmap pilots (docs/roadmap/pilot_plan.md): p2f_dev positions 2-31, two runs of every condition, Stage 0 checkout.
#   bash pilot.sh <gpu> <port> <short> <hf model> <extra vllm args> <out dir name> <conditions> [thinking 0|1]
# Reuses a server already listening on <port>; otherwise starts one (and stops it at the end).
set -uo pipefail
GPU=$1; PORT=$2; M=$3; HF=$4; XV=$5; OUT=$6; CONDS=$7; THINK=${8:-0}
P=/mnt/brain5/scratch/$USER/cse595_project
cd $P
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 PYTHONPATH=$P/${P2F_REPO:-repo_s0}/src P2F_LLAWCO=$P/stage2/llawco/${P2F_CHECKOUT:-LLawCo_s0} P2F_LOG_BLOCKS=1 HF_HOME=$P/hf P2F_MAX_TOKENS=${P2F_MAX_TOKENS:-1024}
: "${P2F_REPO:?set P2F_REPO (frozen pilot copy)}" "${P2F_CHECKOUT:?set P2F_CHECKOUT}"
export P2F_THINKING=$THINK  # always explicit: an inherited P2F_THINKING=1 must not turn a thinking-off run on (review 04)
[ "$THINK" = 1 ] || [ "${P2F_SAMPLING:-0}" = 1 ] || unset P2F_TOP_K P2F_PRESENCE_PENALTY
if [ "${P2F_SAMPLING:-0}" = 1 ]; then : "${P2F_TEMPERATURE:?}" "${P2F_TOP_P:?}"; export P2F_SAMPLING P2F_TEMPERATURE P2F_TOP_P; fi
[ "$(hostname)" = deeplearn21 ] && { echo "dl21 is not used for pilots (maintenance)"; exit 1; }
OWN=0
if ! curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"'; then
  [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i "$GPU")" -lt 2000 ] || { echo "GPU $GPU busy"; exit 1; }
  ( cd ${P2F_REPO:-repo_s0} && GPU=$GPU PORT=$PORT MODEL=$HF MEM=0.85 MAXSEQ=64 MAXLEN=65536 EXTRA="$XV" exec setsid bash scripts/serve_vllm.sh ) >logs/pilot_vllm_${M}_$PORT.log 2>&1 &
  OWN=1
  for i in $(seq 1 200); do curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"' && break; sleep 15; done
  curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"' || { echo "server failed"; exit 1; }
fi
echo "[$(date)] START $OUT $M think=$THINK $CONDS"
python3 ${P2F_REPO:-repo_s0}/scripts/stage2/run_partnr_dialog.py --model "$HF" --short "$M" --port "$PORT" --gpus "$GPU" --workers 12 \
  --split p2f_dev --from-episode 2 --n 32 --chunk 2 --conditions "$CONDS" --out "$P/stage2/$OUT"
echo "[$(date)] END $OUT $M"
if [ "$OWN" = 1 ]; then
  SRV=$(ss -ltnp 2>/dev/null | grep ":$PORT " | grep -oE "pid=[0-9]+" | head -1 | cut -d= -f2); [ -n "$SRV" ] && kill -- -"$(ps -o pgid= -p "$SRV" | tr -d " ")"
fi
