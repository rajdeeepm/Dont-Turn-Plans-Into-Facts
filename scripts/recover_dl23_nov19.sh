#!/usr/bin/env bash
# Restart the Nov 19 job set on deeplearn23 after a reboot (every job below is resumable).
#   bash scripts/recover_dl23_nov19.sh
# GPU 4: Qwen3.5-9B :8012  -> EnactToM (all 300 tasks) + SimToM baseline
# GPU 5: Gemma-4-12B :8030 -> EnactToM (all 300 tasks) + SimToM baseline
# GPU 6,7: large-model panel (Qwen2.5-72B, TP=2) via big_panel.sh
# CPU: cost replay of cached rollouts
set -uo pipefail
ROOT=${ROOT:-/mnt/brain5/scratch/$USER/cse595_project}
cd "$ROOT/repo"
L="$ROOT/logs"
start() { tmux has-session -t "$1" 2>/dev/null || tmux new-session -d -s "$1" "$2"; }
up() { echo "until curl -s -o /dev/null -w %{http_code} 127.0.0.1:$1/v1/models | grep -q 200; do sleep 20; done"; }

start vllm_qwen_pd "GPU=4 PORT=8012 MODEL=Qwen/Qwen3.5-9B MEM=0.85 MAXSEQ=128 MAXLEN=65536 EXTRA='--limit-mm-per-prompt {\"image\":0,\"video\":0}' bash scripts/serve_vllm.sh"
start vllm_gemma_pd "GPU=5 PORT=8030 MODEL=google/gemma-4-12B-it MEM=0.85 MAXSEQ=128 MAXLEN=65536 EXTRA='--limit-mm-per-prompt {\"image\":0,\"audio\":0}' bash scripts/serve_vllm.sh"

start enact_qwen_all "$(up 8012); python3 scripts/stage2/run_enacttom.py --model Qwen/Qwen3.5-9B --short qwen35_9b --port 8012 --gpus 4 --workers 24 --subset all 2>&1 | tee -a $L/enact_qwen35_9b.log"
start enact_gemma_all "$(up 8030); python3 scripts/stage2/run_enacttom.py --model google/gemma-4-12B-it --short gemma4_12b --port 8030 --gpus 5 --workers 24 --subset all 2>&1 | tee -a $L/enact_gemma4_12b.log"

# PARTNR-Dialog (restored) Stage 2: 150 val_mini episodes x raw/prompt/ours (64k context: RoCo prompts grow)
start pd_qwen "$(up 8012); python3 scripts/stage2/run_partnr_dialog.py --model Qwen/Qwen3.5-9B --short qwen35_9b --port 8012 --gpus 4 --workers 12 --split val_mini --n 150 --chunk 5 2>&1 | tee -a $L/pd_qwen35_9b.log"
start pd_gemma "$(up 8030); python3 scripts/stage2/run_partnr_dialog.py --model google/gemma-4-12B-it --short gemma4_12b --port 8030 --gpus 5 --workers 12 --split val_mini --n 150 --chunk 5 2>&1 | tee -a $L/pd_gemma4_12b.log"
S=simtom_prompt
for m in "qwen35_9b 8012" "gemma4_12b 8030"; do
  set -- $m
  start "q_simtom_$1" "WORKERS=96 bash scripts/queue.sh $1 $2 '--mode probes --split test --load high --conditions $S' '--mode probes --split test --conditions $S' '--mode probes --split all --variants variants_wording.jsonl --tag wording --conditions $S' '--mode rollouts --split test --conditions $S' 2>&1 | tee -a $L/q_simtom_$1.log"
done

# finished Nov 19 (resumable no-op, but it would reload 145 GB of weights):
# start q_big_gpu67 "TP=2 GPU=6,7 PORT=8021 bash scripts/run_panel.sh qwen25_72b 2>&1 | tee -a $L/q_big_panel.log"
[ -s "$ROOT/cost.json" ] || start cost_replay "OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 ../.venv/bin/python scripts/cost_analysis.py --limit 150 --out ../cost.json 2>&1 | tee $L/cost_replay.log"
tmux ls
