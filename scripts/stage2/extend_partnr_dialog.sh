#!/usr/bin/env bash
# Extend PARTNR-Dialog from the first 150 val_mini episodes to all 369 (same protocol, fixed order).
# Two vLLM replicas per model (GPUs 4+6 Qwen, 5+7 Gemma); per model one driver ascends from episode 150,
# one descends from the end; both skip chunks the other has started. Run from the project root on dl23.
cd /mnt/brain5/scratch/rajdeepm/cse595_project
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6
serve() {  # session gpu port model extra
  cat > "/tmp/rajdeepm_serve_$1.sh" <<EOF
cd /mnt/brain5/scratch/rajdeepm/cse595_project/repo
GPU=$2 PORT=$3 MODEL=$4 MEM=0.85 MAXSEQ=128 MAXLEN=65536 EXTRA='$5' bash scripts/serve_vllm.sh
EOF
  tmux new -d -s "$1" "bash /tmp/rajdeepm_serve_$1.sh"
}
serve vllm_qwen_pd 4 8012 Qwen/Qwen3.5-9B '--limit-mm-per-prompt {"image":0,"video":0}'
serve vllm_qwen_pd2 6 8013 Qwen/Qwen3.5-9B '--limit-mm-per-prompt {"image":0,"video":0}'
serve vllm_gemma_pd 5 8030 google/gemma-4-12B-it '--limit-mm-per-prompt {"image":0,"audio":0}'
serve vllm_gemma_pd2 7 8031 google/gemma-4-12B-it '--limit-mm-per-prompt {"image":0,"audio":0}'
drive() {  # session model short port gpu extra
  tmux new -d -s "$1" "until curl -s 127.0.0.1:$4/v1/models | grep -q id; do sleep 15; done; \
    python3 repo/scripts/stage2/run_partnr_dialog.py --model $2 --short $3 --port $4 --gpus $5 --workers 12 \
    --split val_mini --n 369 --chunk 5 --skip-started $6 2>&1 | tee -a logs/pd3_$1.log"
}
drive pdx_qwen_a Qwen/Qwen3.5-9B qwen35_9b 8012 4 "--from-episode 150"
drive pdx_qwen_b Qwen/Qwen3.5-9B qwen35_9b 8013 6 "--from-episode 260 --reverse"
drive pdx_gemma_a google/gemma-4-12B-it gemma4_12b 8030 5 "--from-episode 150"
drive pdx_gemma_b google/gemma-4-12B-it gemma4_12b 8031 7 "--from-episode 260 --reverse"
