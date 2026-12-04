#!/usr/bin/env bash
# Stage 0 smoke runner against an ALREADY RUNNING server (s0_smoke.sh starts its own): every condition, block logging on.
#   bash s0_smoke_run.sh <gpu> <port> <short> <hf model> <out dir name> [n episodes]
set -uo pipefail
GPU=$1; PORT=$2; M=$3; HF=$4; OUT=$5; N=${6:-2}
P=/mnt/brain5/scratch/$USER/cse595_project
cd $P
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 PYTHONPATH=$P/${P2F_REPO:-repo_s0}/src P2F_LLAWCO=$P/stage2/llawco/${P2F_CHECKOUT:-LLawCo_s0} P2F_LOG_BLOCKS=1 HF_HOME=$P/hf
[ "$(hostname)" = deeplearn21 ] && export P2F_SYS_GL=$P/stage2/gl_dl21/lib
curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"' || { echo "no server on $PORT"; exit 1; }
echo "[$(date)] START $OUT $M"
python3 ${P2F_REPO:-repo_s0}/scripts/stage2/run_partnr_dialog.py --model "$HF" --short "$M" --port "$PORT" --gpus "$GPU" --workers 8 \
  --split p2f_dev --n "$N" --chunk "$N" --conditions raw,full,full_t,advice_t,evu_t --out "$P/stage2/$OUT"
IDS=$(python3 -c "import json;print(\",\".join(e[1] for e in json.load(open('${P2F_REPO:-repo_s0}/data/partnr_splits.json'))[\"splits\"][\"p2f_dev\"][\"episodes\"][:$N]))")
python3 ${P2F_REPO:-repo_s0}/scripts/stage2/s0_check.py "$P/stage2/$OUT/$M" raw,full,full_t,advice_t,evu_t "$IDS"
echo "[$(date)] END $OUT $M"
