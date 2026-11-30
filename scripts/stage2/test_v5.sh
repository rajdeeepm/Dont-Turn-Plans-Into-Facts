#!/usr/bin/env bash
# Test-split confirmation (val_mini episodes 0-149, the frozen test set) of the dev finding: raw replicate (noise
# floor) and the oracle-grounded decision-time check (upper bound), run next to the existing raw/prompt/ours
# results in stage2/results_dialog. Uses commitments v5.2 (repo/src_v52) via PYTHONPATH.
#   bash repo/scripts/stage2/test_v5.sh <gpu> <short>     e.g. 5 qwen35_9b
cd /mnt/brain5/scratch/rajdeepm/cse595_project
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6
export PYTHONPATH=$PWD/repo/src_v52:$PWD/repo/src
[ "$(hostname -s)" = deeplearn21 ] && [ -d stage2/gl_dl21/lib ] && export P2F_SYS_GL=$PWD/stage2/gl_dl21/lib
GPU=$1; SHORT=$2; PORT=$((8046 + GPU))
QV='--limit-mm-per-prompt {"image":0,"video":0}'
GV='--limit-mm-per-prompt {"image":0,"audio":0}'
case "$SHORT" in
  qwen35_9b) HF=Qwen/Qwen3.5-9B; XV=$QV ;;
  qwen35_4b) HF=Qwen/Qwen3.5-4B; XV=$QV ;;
  gemma4_e4b) HF=google/gemma-4-E4B-it; XV=$GV ;;
  gemma4_31b) HF=google/gemma-4-31B-it; XV=$GV ;;
  *) echo "unknown model $SHORT"; exit 1 ;;
esac
cat > "/tmp/rajdeepm_test_srv_$SHORT.sh" <<EOT
cd /mnt/brain5/scratch/rajdeepm/cse595_project/repo
GPU=$GPU PORT=$PORT MODEL=$HF MEM=0.90 MAXSEQ=64 MAXLEN=65536 EXTRA='$XV' bash scripts/serve_vllm.sh
EOT
tmux new -d -s "vllm_test_$SHORT" "bash /tmp/rajdeepm_test_srv_$SHORT.sh"
ok=0
for i in $(seq 1 240); do
  curl -s "127.0.0.1:$PORT/v1/models" | grep -q '"id"' && { ok=1; break; }
  tmux has-session -t "vllm_test_$SHORT" 2>/dev/null || break
  sleep 15
done
if [ $ok = 1 ]; then
  echo "[$(date)] TEST START $SHORT on GPU $GPU (episodes 0-149: ${CONDS:-raw2,oracle3})"
  python3 repo/scripts/stage2/run_partnr_dialog.py --model "$HF" --short "$SHORT" --port "$PORT" --gpus "$GPU" \
    --workers 12 --split val_mini --n 150 --from-episode 0 --chunk 5 --conditions "${CONDS:-raw2,oracle3}" \
    --out "$PWD/stage2/results_dialog"
  echo "[$(date)] TEST DONE $SHORT"
else
  echo "[$(date)] TEST SERVER FAILED $SHORT"
fi
tmux kill-session -t "vllm_test_$SHORT" 2>/dev/null
for i in $(seq 1 60); do
  [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i "$GPU")" -lt 2000 ] && break; sleep 5
done
