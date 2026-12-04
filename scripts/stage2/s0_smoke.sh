#!/usr/bin/env bash
# Roadmap Stage 0 smoke test (not scored; CONDS and P2F_THINKING=1 may be set in the environment): the patched LLawCo_s0 checkout on 2 development episodes, every condition.
#   bash s0_smoke.sh <gpu> <port> <short> <hf model> <extra vllm args> [out dir name] [n episodes]
set -uo pipefail
GPU=$1; PORT=$2; M=$3; HF=$4; XV=$5; OUT=${6:-results_s0_smoke2}; N=${7:-2}
P=/mnt/brain5/scratch/$USER/cse595_project
cd $P
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 PYTHONPATH=$P/${P2F_REPO:-repo_s0}/src P2F_LLAWCO=$P/stage2/llawco/${P2F_CHECKOUT:-LLawCo_s0} P2F_LOG_BLOCKS=1 HF_HOME=$P/hf P2F_MAX_TOKENS=${P2F_MAX_TOKENS:-1024}
export P2F_THINKING=${P2F_THINKING:-0}  # explicit in the manifest
[ "$(hostname)" = deeplearn21 ] && export P2F_SYS_GL=$P/stage2/gl_dl21/lib
OWN=0
if ! curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"'; then  # reuse a running server, else start one
  [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i "$GPU")" -lt 2000 ] || { echo "GPU $GPU busy"; exit 1; }
  ( cd ${P2F_REPO:-repo_s0} && GPU=$GPU PORT=$PORT MODEL=$HF MEM=0.85 MAXSEQ=64 MAXLEN=65536 EXTRA="$XV" exec setsid bash scripts/serve_vllm.sh ) >logs/s0_vllm_$M.log 2>&1 &
  OWN=1
  for i in $(seq 1 160); do curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"' && break; sleep 15; done
  curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"' || { echo "server failed"; exit 1; }
fi
echo "[$(date)] START s0 smoke $M"
python3 ${P2F_REPO:-repo_s0}/scripts/stage2/run_partnr_dialog.py --model "$HF" --short "$M" --port "$PORT" --gpus "$GPU" --workers 8 \
  --split p2f_dev --n "$N" --chunk "$N" --conditions "${CONDS:-raw,full,full_t,advice_t,evu_t}" --out "$P/stage2/$OUT"
IDS=$(python3 -c "import json;print(\",\".join(e[1] for e in json.load(open('${P2F_REPO:-repo_s0}/data/partnr_splits.json'))[\"splits\"][\"p2f_dev\"][\"episodes\"][:$N]))")
python3 ${P2F_REPO:-repo_s0}/scripts/stage2/s0_check.py "$P/stage2/$OUT/$M" "${CONDS:-raw,full,full_t,advice_t,evu_t}" "$IDS"
SRV=""; [ "$OWN" = 1 ] && SRV=$(ss -ltnp 2>/dev/null | grep ":$PORT " | grep -oE "pid=[0-9]+" | head -1 | cut -d= -f2); [ -n "$SRV" ] && kill -- -"$(ps -o pgid= -p "$SRV" | tr -d " ")"
echo "[$(date)] END s0 smoke $M"
