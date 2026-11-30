#!/usr/bin/env bash
# v5 development round on DEV episodes only (val_mini 150..END-1; episodes 0-149 are the test set and are never
# used for tuning). One GPU queue per argument, from the project root on dl23:
#   END=200 bash repo/scripts/stage2/dev_v5.sh gpu4      (gpu5 / gpu6 / gpu7)
# Output: stage2/results_dialog_dev/<model>/{raw,ours,ours2,check}/
cd /mnt/brain5/scratch/rajdeepm/cse595_project
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6
# dl21 lacks the system libOpenGL.so.0 that habitat-sim needs (see run_partnr_dialog.py SYS_GL)
[ "$(hostname -s)" = deeplearn21 ] && [ -d stage2/gl_dl21/lib ] && export P2F_SYS_GL=$PWD/stage2/gl_dl21/lib
END=${END:-200}
D=repo/scripts/stage2/run_partnr_dialog.py
devrun() {  # gpu port hf short extra_vllm extra_driver
  local gpu=$1 port=$2 hf=$3 short=$4 xv=$5 xd=$6
  cat > "/tmp/rajdeepm_dev_$short.sh" <<EOT
cd /mnt/brain5/scratch/rajdeepm/cse595_project/repo
GPU=$gpu PORT=$port MODEL=$hf MEM=0.90 MAXSEQ=64 MAXLEN=65536 EXTRA='$xv' bash scripts/serve_vllm.sh
EOT
  tmux new -d -s "vllm_dev_$short" "bash /tmp/rajdeepm_dev_$short.sh"
  local ok=0
  for i in $(seq 1 240); do
    curl -s "127.0.0.1:$port/v1/models" | grep -q '"id"' && { ok=1; break; }
    tmux has-session -t "vllm_dev_$short" 2>/dev/null || break
    sleep 15
  done
  if [ $ok = 1 ]; then
    echo "[$(date)] DEV START $short on GPU $gpu (episodes 150-$((END-1)))"
    python3 $D --model "$hf" --short "$short" --port "$port" --gpus "$gpu" --workers 12 \
      --split val_mini --n "$END" --from-episode 150 --chunk 5 --conditions "${CONDS:-raw,ours,ours2,check}" \
      --out "$PWD/stage2/results_dialog_dev" $xd
    echo "[$(date)] DEV DONE $short"
  else
    echo "[$(date)] DEV SERVER FAILED $short"
  fi
  tmux kill-session -t "vllm_dev_$short" 2>/dev/null
  for i in $(seq 1 60); do
    [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i $gpu)" -lt 2000 ] && break; sleep 5
  done
}
QV='--limit-mm-per-prompt {"image":0,"video":0}'
GV='--limit-mm-per-prompt {"image":0,"audio":0}'
case "$1" in  # the two planners v4 hurt most, one more per family
  gpu5) devrun 5 8051 Qwen/Qwen3.5-9B qwen35_9b "$QV" "" ;;
  gpu6) devrun 6 8052 google/gemma-4-E4B-it gemma4_e4b "$GV" "" ;;
  gpu7) devrun 7 8053 Qwen/Qwen3.5-4B qwen35_4b "$QV" "" ;;
  gpu4) devrun 4 8050 google/gemma-4-12B-it gemma4_12b "$GV" "" ;;  # only if GPU 4 is free (Haebin)
esac
echo "[$(date)] DEV QUEUE $1 DONE"
