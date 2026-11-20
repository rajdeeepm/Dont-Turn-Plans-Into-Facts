#!/usr/bin/env bash
# GPU 6 after tracker training: Mistral-Small-3.2-24B rewrites the TEST messages (a different family than the
# Gemma rewrites used for training), then the GPU is released.
cd /mnt/brain5/scratch/rajdeepm/cse595_project/repo
while tmux has-session -t train_tracker 2>/dev/null; do sleep 30; done
X='--limit-mm-per-prompt {"image":0}'
tmux new-session -d -s vllm_para_mistral "GPU=6 PORT=8051 MODEL=mistralai/Mistral-Small-3.2-24B-Instruct-2506 MEM=0.85 MAXSEQ=256 MAXLEN=4096 EXTRA='$X' bash scripts/serve_vllm.sh"
until curl -s -o /dev/null -w %{http_code} 127.0.0.1:8051/v1/models | grep -q 200; do sleep 20; done
../.venv/bin/python scripts/paraphrase_natural.py run --which test --url http://127.0.0.1:8051/v1 --model mistralai/Mistral-Small-3.2-24B-Instruct-2506 --n 1 --workers 192 --temperature 0.8
tmux kill-session -t vllm_para_mistral
echo GPU6 CHAIN DONE
