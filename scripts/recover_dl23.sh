#!/usr/bin/env bash
# Restart the Stage 1 experiment stack on deeplearn23 after a reboot (all jobs are resumable).
#   bash scripts/recover_dl23.sh
# Servers: Qwen3.5-9B on GPU 4 (:8000, guidance grammar backend), Gemma-4-12B on GPU 5 (:8001).
# Queues: remaining test probes/rollouts, wording-robustness set, then dev-high (Qwen) + thinking subset.
set -uo pipefail
ROOT=${ROOT:-/mnt/brain5/scratch/$USER/cse595_project}
cd "$ROOT/repo"
start() { tmux has-session -t "$1" 2>/dev/null || tmux new-session -d -s "$1" "$2"; }
start vllm_qwen "GPU=4 PORT=8000 MODEL=Qwen/Qwen3.5-9B MEM=0.85 EXTRA='--limit-mm-per-prompt {\"image\":0,\"video\":0} --structured-outputs-config {\"backend\":\"guidance\"}' bash scripts/serve_vllm.sh"
start vllm_gemma "GPU=5 PORT=8001 MODEL=google/gemma-4-12B-it MEM=0.85 EXTRA='--limit-mm-per-prompt {\"image\":0,\"audio\":0}' bash scripts/serve_vllm.sh"
Q="bash $ROOT/repo/scripts/queue.sh"
L="$ROOT/logs"
for m in "qwen35_9b 8000" "gemma4_12b 8001"; do
  set -- $m
  start "q_testours_$1" "$Q $1 $2 '--mode probes --split test --conditions ours,ours_gold' '--mode probes --split test --load high --conditions ours,ours_gold' '--mode rollouts --split test' 2>&1 | tee -a $L/q_testours_$1.log"
  start "q_wording_$1" "$Q $1 $2 '--mode probes --split all --variants variants_wording.jsonl --tag wording' 2>&1 | tee -a $L/q_wording_$1.log"
done
start q_tail_qwen35_9b "while tmux has-session -t q_testours_qwen35_9b 2>/dev/null; do sleep 60; done; $Q qwen35_9b 8000 '--mode probes --split dev --load high' 2>&1 | tee -a $L/q_tail_qwen35_9b.log"
# Thinking-on arm (GPUs 6/7, planner thinks; parser fixed: thinking off + grammar).
start vllm_qwen_think "GPU=6 PORT=8010 MODEL=Qwen/Qwen3.5-9B MEM=0.88 MAXSEQ=256 MAXLEN=12288 EXTRA='--limit-mm-per-prompt {\"image\":0,\"video\":0}' bash scripts/serve_vllm.sh"
start vllm_gemma_think "GPU=7 PORT=8011 MODEL=google/gemma-4-12B-it MEM=0.88 MAXSEQ=256 MAXLEN=12288 EXTRA='--limit-mm-per-prompt {\"image\":0,\"audio\":0}' bash scripts/serve_vllm.sh"
C=raw_history,speech_act_prompt,tagged_memory,evu_prompt,coop_rules_prompt,ours,ours_notype
for m in "qwen35_9b 8010" "gemma4_12b 8011"; do
  set -- $m
  start "q_think_$1" "WORKERS=256 $Q $1 $2 '--mode probes --split test --load high --conditions $C --thinking' '--mode probes --split all --variants variants_wording.jsonl --tag wording --conditions $C --thinking' '--mode probes --split test --conditions $C --thinking' '--mode rollouts --split test --limit 300 --conditions $C --thinking' '--mode probes --split test --load high --limit 300 --conditions $C --thinking --seed 1' '--mode probes --split test --load high --limit 300 --conditions $C --thinking --seed 2' 2>&1 | tee -a $L/q_think_$1.log"
done
tmux ls
