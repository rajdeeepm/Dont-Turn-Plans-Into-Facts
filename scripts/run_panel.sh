#!/usr/bin/env bash
# Generality panel: for each model, start a vLLM server, run the fixed panel subset, stop the server.
#   GPU=0 PORT=8020 bash scripts/run_panel.sh qwen25_7b qwen3_8b ...     (TP=2 GPU=0,1 for 70B)
# Non-reasoning models run without the JSON grammar (validated: same validity, ~2.6x faster);
# reasoning models (r1_*, gptoss_*) run with --thinking (bigger budget, recommended sampling).
set -uo pipefail
: "${GPU:?}" ; PORT=${PORT:-8020}; TP=${TP:-1}
ROOT=${ROOT:-/mnt/brain5/scratch/$USER/cse595_project}
cd "$ROOT/repo"
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6
CONDS=${CONDS:-raw_history,speech_act_prompt,evu_prompt,ours,ours_notype}
# RUNX: extra run_experiment flags, e.g. CONDS=ours_learned RUNX='--tracker-url http://127.0.0.1:8041/v1'
RUNX=${RUNX:-}
for short in "$@"; do
  hf=$(../.venv/bin/python -c "from p2f.llm.backend import MODELS; print(MODELS['$short'][0])")
  case "$hf" in
    Qwen/Qwen3.5*|Qwen/Qwen3.6*) X='--limit-mm-per-prompt {"image":0,"video":0}' ;;
    google/gemma-4*) X='--limit-mm-per-prompt {"image":0,"audio":0}' ;;
    google/gemma-3*|mistralai/Mistral-Small-3.2*) X='--limit-mm-per-prompt {"image":0}' ;;
    *) X='' ;;
  esac
  case "$short" in r1_*|gptoss_*) MODE="--thinking"; LEN=16384 ;; *) MODE="--no-guided"; LEN=8192 ;; esac
  case "$short" in olmo2_*) LEN=4096 ;; esac   # OLMo-2 has a 4k context
  # models whose free-form output is not parseable JSON run with the grammar (the main protocol)
  case "$short" in granite*) MODE="" ;; esac
  [ "$TP" -gt 1 ] && X="$X --tensor-parallel-size $TP"
  echo "[$(date)] PANEL $short ($hf) on GPU $GPU:$PORT mode=$MODE"
  sess="panel_srv_$PORT"
  tmux kill-session -t "$sess" 2>/dev/null
  tmux new-session -d -s "$sess" "GPU=$GPU PORT=$PORT MODEL=$hf MEM=0.88 MAXSEQ=192 MAXLEN=$LEN EXTRA='$X' bash scripts/serve_vllm.sh"
  ok=0
  for i in $(seq 1 240); do
    curl -s -o /dev/null -w "%{http_code}" "127.0.0.1:$PORT/v1/models" | grep -q 200 && { ok=1; break; }
    tmux has-session -t "$sess" 2>/dev/null || break
    sleep 15
  done
  if [ $ok = 1 ]; then
    ../.venv/bin/python scripts/run_experiment.py --model "$short" --base-url "http://127.0.0.1:$PORT/v1" \
      --mode probes --split all --variants variants_panel.jsonl --tag panel --conditions $CONDS $MODE $RUNX \
      --workers 192 --out ../outputs --cache ../cache
    echo "[$(date)] PANEL DONE $short"
  else
    echo "[$(date)] PANEL FAILED TO START $short (see logs/vllm_$(basename $hf)_$PORT.log)"
  fi
  tmux kill-session -t "$sess" 2>/dev/null
  for i in $(seq 1 60); do
    used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i ${GPU%%,*}); [ "$used" -lt 1000 ] && break; sleep 3
  done
done
echo "[$(date)] PANEL QUEUE DONE"
