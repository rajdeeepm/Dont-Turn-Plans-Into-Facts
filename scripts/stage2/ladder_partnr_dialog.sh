#!/usr/bin/env bash
# PARTNR-Dialog across model sizes and families (same 150 episodes, same protocol as Qwen3.5-9B / Gemma-4-12B).
# One GPU per model at a time; each GPU works through its own queue.
#   bash repo/scripts/stage2/ladder_partnr_dialog.sh gpu4   (or gpu5 / gpu6 / gpu7), run from the project root
cd /mnt/brain5/scratch/rajdeepm/cse595_project
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6
run() {  # gpu port hf_model short extra_vllm extra_driver
  local gpu=$1 port=$2 hf=$3 short=$4 xv=$5 xd=$6
  cat > "/tmp/rajdeepm_ladder_$short.sh" <<EOF
cd /mnt/brain5/scratch/rajdeepm/cse595_project/repo
GPU=$gpu PORT=$port MODEL=$hf MEM=0.90 MAXSEQ=64 MAXLEN=65536 EXTRA='$xv' bash scripts/serve_vllm.sh
EOF
  tmux new -d -s "vllm_ladder_$short" "bash /tmp/rajdeepm_ladder_$short.sh"
  local ok=0
  for i in $(seq 1 240); do
    curl -s "127.0.0.1:$port/v1/models" | grep -q '"id"' && { ok=1; break; }
    tmux has-session -t "vllm_ladder_$short" 2>/dev/null || break
    sleep 15
  done
  if [ $ok = 1 ]; then
    echo "[$(date)] START $short on GPU $gpu"
    python3 repo/scripts/stage2/run_partnr_dialog.py --model "$hf" --short "$short" --port "$port" --gpus "$gpu" \
      --workers 12 --split val_mini --n 150 --chunk 5 $xd
    echo "[$(date)] DONE $short"
  else
    echo "[$(date)] SERVER FAILED $short (logs/vllm_$(basename $hf)_$port.log)"
  fi
  tmux kill-session -t "vllm_ladder_$short" 2>/dev/null
  for i in $(seq 1 60); do
    [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i $gpu)" -lt 2000 ] && break; sleep 5
  done
}
QV='--limit-mm-per-prompt {"image":0,"video":0}'
GV='--limit-mm-per-prompt {"image":0,"audio":0}'
MV='--limit-mm-per-prompt {"image":0}'
case "$1" in
  gpu4) run 4 8040 Qwen/Qwen3.5-4B qwen35_4b "$QV" ""
        run 4 8040 mistralai/Mistral-Small-3.2-24B-Instruct-2506 mistral_small32 "$MV" "--no-template-kwargs" ;;
  gpu5) run 5 8041 google/gemma-4-E4B-it gemma4_e4b "$GV" ""
        run 5 8041 Qwen/Qwen3.6-35B-A3B qwen36_35b_a3b "$QV" "" ;;
  gpu6) run 6 8042 Qwen/Qwen3.5-27B qwen35_27b "$QV" "" ;;
  gpu7) run 7 8043 google/gemma-4-31B-it gemma4_31b "$GV" "" ;;
esac
echo "[$(date)] QUEUE $1 DONE"
