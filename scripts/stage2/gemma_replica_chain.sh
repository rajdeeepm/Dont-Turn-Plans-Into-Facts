#!/usr/bin/env bash
# GPU 7 after the Gemma Stage 1 queue: drop the tracker server, serve a second Gemma replica, run the
# second PARTNR-Dialog driver (episodes 90-149, reverse, skipping chunks the first driver started).
cd /mnt/brain5/scratch/rajdeepm/cse595_project
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6
while tmux has-session -t q_nat_gemma4_12b 2>/dev/null; do sleep 60; done
tmux kill-session -t vllm_tracker_nat 2>/dev/null; sleep 30
cat > /tmp/rajdeepm_serve_gemma_pd2.sh <<'EOF'
cd /mnt/brain5/scratch/rajdeepm/cse595_project/repo
GPU=7 PORT=8031 MODEL=google/gemma-4-12B-it MEM=0.85 MAXSEQ=128 MAXLEN=65536 \
  EXTRA='--limit-mm-per-prompt {"image":0,"audio":0}' bash scripts/serve_vllm.sh
EOF
tmux new -d -s vllm_gemma_pd2 "bash /tmp/rajdeepm_serve_gemma_pd2.sh"
until curl -s 127.0.0.1:8031/v1/models | grep -q gemma; do sleep 15; done
python3 repo/scripts/stage2/run_partnr_dialog.py --model google/gemma-4-12B-it --short gemma4_12b --port 8031 \
  --gpus 7 --workers 12 --split val_mini --n 150 --chunk 5 --from-episode 90 --reverse --skip-started \
  2>&1 | tee -a logs/pd2b_gemma4_12b.log
