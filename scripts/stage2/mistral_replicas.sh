#!/usr/bin/env bash
# Speed up the Mistral-Small-3.2 ladder run with two more server replicas (GPUs 6, 7) once those queues are done.
# The original driver (GPU 4) ascends from episode 0 in stage2/results_dialog; replica b descends 150 -> 100 and
# replica c descends 100 -> 60, each in its own out dir so no two processes ever write the same log. A sync loop
# moves every FINISHED replica chunk into the main dir (rename, not in-place copy), where the ascending driver
# then finds it cached and skips it. Run from the project root on dl23.
cd /mnt/brain5/scratch/rajdeepm/cse595_project
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6
HF=mistralai/Mistral-Small-3.2-24B-Instruct-2506
MAIN=stage2/results_dialog/mistral_small32
rep() {  # session gpu port out n from
  cat > "/tmp/rajdeepm_serve_$1.sh" <<EOF
cd /mnt/brain5/scratch/rajdeepm/cse595_project/repo
GPU=$2 PORT=$3 MODEL=$HF MEM=0.90 MAXSEQ=64 MAXLEN=65536 EXTRA='--limit-mm-per-prompt {"image":0}' bash scripts/serve_vllm.sh
EOF
  tmux new -d -s "vllm_$1" "bash /tmp/rajdeepm_serve_$1.sh"
  tmux new -d -s "$1" "until curl -s 127.0.0.1:$3/v1/models | grep -q id; do sleep 15; done; \
    python3 repo/scripts/stage2/run_partnr_dialog.py --model $HF --short mistral_small32 --port $3 --gpus $2 \
    --workers 12 --split val_mini --n $5 --from-episode $6 --reverse --chunk 5 --no-template-kwargs --out $4 \
    2>&1 | tee -a logs/$1.log; tmux kill-session -t vllm_$1"
}
rep ladder_gpu6 6 8044 stage2/results_dialog_b 150 100
rep ladder_gpu7 7 8045 stage2/results_dialog_c 100 60
tmux new -d -s mistral_sync "while true; do live=0; \
  for s in ladder_gpu4 ladder_gpu6 ladder_gpu7; do tmux has-session -t \$s 2>/dev/null && live=1; done; \
  for src in stage2/results_dialog_b/mistral_small32 stage2/results_dialog_c/mistral_small32; do \
    for l in \$src/*/*/run.log; do [ -f \$l ] || continue; grep -q 'Metrics Across All Runs' \$l || continue; \
      rel=\${l#\$src/}; dst=$MAIN/\$rel; \
      if [ -f \$dst ] && grep -q 'Metrics Across All Runs' \$dst; then continue; fi; \
      mkdir -p \$(dirname \$dst); cp \$l \$dst.tmp && mv -f \$dst.tmp \$dst; echo \"\$(date) synced \$rel\"; \
    done; done; \
  [ \$live = 1 ] || break; sleep 120; done 2>&1 | tee -a logs/mistral_sync.log"
