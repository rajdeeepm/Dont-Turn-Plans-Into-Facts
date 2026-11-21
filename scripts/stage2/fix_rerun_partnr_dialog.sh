#!/usr/bin/env bash
# After the two LLawCo fixes (patch_llawco.py: per-episode ledger reset, non-fatal graph bookkeeping), per model:
#   1. quarantine every `ours` chunk that started before the fix and re-run `ours` on the 150 episodes
#      (raw / prompt never used the ledger, so they stand), and
#   2. re-run, one process each, the raw / prompt episodes that crashed in LLawCo's bookkeeping; with greedy
#      decoding the non-crashed episodes would replay identically under the fix, so only these change.
# Each GPU queue waits for that GPU's ladder queue to end.  bash repo/scripts/stage2/fix_rerun_partnr_dialog.sh gpu5
cd /mnt/brain5/scratch/rajdeepm/cse595_project
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6
D=repo/scripts/stage2/run_partnr_dialog.py
fixrun() {  # gpu port hf short extra_vllm extra_driver
  local gpu=$1 port=$2 hf=$3 short=$4 xv=$5 xd=$6
  cat > "/tmp/rajdeepm_fix_$short.sh" <<EOF
cd /mnt/brain5/scratch/rajdeepm/cse595_project/repo
GPU=$gpu PORT=$port MODEL=$hf MEM=0.90 MAXSEQ=64 MAXLEN=65536 EXTRA='$xv' bash scripts/serve_vllm.sh
EOF
  python3 repo/scripts/stage2/quarantine_leaky_ours.py "$short"
  tmux new -d -s "vllm_fix_$short" "bash /tmp/rajdeepm_fix_$short.sh"
  local ok=0
  for i in $(seq 1 240); do
    curl -s "127.0.0.1:$port/v1/models" | grep -q '"id"' && { ok=1; break; }
    tmux has-session -t "vllm_fix_$short" 2>/dev/null || break
    sleep 15
  done
  if [ $ok = 1 ]; then
    echo "[$(date)] FIX START $short on GPU $gpu"
    python3 $D --short "$short" --summary > /dev/null
    for c in raw prompt; do
      eps=$(python3 -c "import json,sys; print(','.join(str(r['episode']) for r in map(json.loads, open(sys.argv[1])) \
        if r['cond']==sys.argv[2] and r['crashed'] and r['episode']<150))" \
        stage2/results_dialog/$short/results.jsonl $c)
      echo "[$(date)] $short $c crashed episodes to re-run: ${eps:-none}"
      [ -n "$eps" ] && python3 $D --model "$hf" --short "$short" --port "$port" --gpus "$gpu" --workers 2 \
        --split val_mini --conditions $c --episodes "$eps" --out stage2/results_dialog_crashfix $xd &
    done
    python3 $D --model "$hf" --short "$short" --port "$port" --gpus "$gpu" --workers 10 \
      --split val_mini --n 150 --chunk 5 --conditions ours $xd
    wait
    python3 $D --short "$short" --summary
    echo "[$(date)] FIX DONE $short"
  else
    echo "[$(date)] FIX SERVER FAILED $short"
  fi
  tmux kill-session -t "vllm_fix_$short" 2>/dev/null
  for i in $(seq 1 60); do
    [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i $gpu)" -lt 2000 ] && break; sleep 5
  done
}
QV='--limit-mm-per-prompt {"image":0,"video":0}'
GV='--limit-mm-per-prompt {"image":0,"audio":0}'
MV='--limit-mm-per-prompt {"image":0}'
while tmux has-session -t "ladder_$1" 2>/dev/null; do sleep 60; done
case "$1" in
  gpu4) fixrun 4 8050 mistralai/Mistral-Small-3.2-24B-Instruct-2506 mistral_small32 "$MV" "--no-template-kwargs"
        fixrun 4 8050 google/gemma-4-E4B-it gemma4_e4b "$GV" "" ;;
  gpu5) fixrun 5 8051 Qwen/Qwen3.6-35B-A3B qwen36_35b_a3b "$QV" ""
        fixrun 5 8051 Qwen/Qwen3.5-4B qwen35_4b "$QV" "" ;;
  gpu6) fixrun 6 8052 Qwen/Qwen3.5-27B qwen35_27b "$QV" ""
        fixrun 6 8052 Qwen/Qwen3.5-9B qwen35_9b "$QV" "" ;;
  gpu7) fixrun 7 8053 google/gemma-4-31B-it gemma4_31b "$GV" ""
        fixrun 7 8053 google/gemma-4-12B-it gemma4_12b "$GV" "" ;;
esac
echo "[$(date)] FIX QUEUE $1 DONE"
