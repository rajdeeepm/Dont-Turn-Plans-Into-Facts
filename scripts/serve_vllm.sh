#!/usr/bin/env bash
# Serve one model with vLLM's OpenAI-compatible API on a SHARED DL machine. Run inside tmux.
#   GPU=2 PORT=8000 MODEL=meta-llama/Llama-3.1-8B-Instruct MEM=0.35 bash scripts/serve_vllm.sh
#   GPU=3 PORT=8001 MODEL=Qwen/Qwen2.5-7B-Instruct          MEM=0.35 bash scripts/serve_vllm.sh
# Check `nvidia-smi` first and set MEM to a fraction that is actually free on that GPU.
# EXTRA passes further vLLM flags, e.g. for text-only use of a multimodal model:
#   EXTRA='--limit-mm-per-prompt {"image":0,"video":0}'
mkdir -p "${ROOT:-/mnt/brain5/scratch/$USER/cse595_project}/logs"
set -euo pipefail
: "${GPU:?set GPU to the agreed GPU index}"
: "${MODEL:?set MODEL}"
PORT=${PORT:-8000}
MEM=${MEM:-0.35}   # 0.35 x 96 GB ~ 34 GB: weights (~16 GB) + KV cache for many parallel requests
ROOT=${ROOT:-/mnt/brain5/scratch/$USER/cse595_project}
export CUDA_VISIBLE_DEVICES=$GPU OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 HF_HOME="$ROOT/hf"
export PATH="$ROOT/.venv/bin:$PATH"   # JIT kernels (e.g. gpt-oss) need ninja from the venv
"$ROOT/.venv/bin/vllm" serve "$MODEL" \
  --host 127.0.0.1 --port "$PORT" \
  --gpu-memory-utilization "$MEM" \
  --max-model-len ${MAXLEN:-8192} --max-num-seqs ${MAXSEQ:-128} \
  --enable-prefix-caching --seed 0 \
  --generation-config vllm \
  ${EXTRA:-} \
  2>&1 | tee -a "$ROOT/logs/vllm_$(basename "$MODEL")_$PORT.log"
