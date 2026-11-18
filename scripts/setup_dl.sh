#!/usr/bin/env bash
# One-time setup on a DL machine. Everything (uv, Python, venv, caches, weights) lives on scratch,
# not /home, which is nearly full. No sudo needed.
#   bash scripts/setup_dl.sh        (run from $ROOT/repo, ideally inside tmux)
set -euo pipefail
ROOT=${ROOT:-/mnt/brain5/scratch/$USER/cse595_project}
mkdir -p "$ROOT"/{bin,hf,uv-cache,uv-python,outputs,logs}
export UV_CACHE_DIR="$ROOT/uv-cache" UV_PYTHON_INSTALL_DIR="$ROOT/uv-python" HF_HOME="$ROOT/hf"
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6
if [ ! -x "$ROOT/bin/uv" ]; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$ROOT/bin" UV_NO_MODIFY_PATH=1 sh
fi
UV="$ROOT/bin/uv"
cd "$ROOT/repo"
[ -x "$ROOT/.venv/bin/python" ] || "$UV" venv -p 3.12 "$ROOT/.venv"
# Blackwell (sm_120) needs CUDA 12.8+ torch builds; --torch-backend=auto picks them from the driver.
"$UV" pip install --python "$ROOT/.venv/bin/python" -e ".[dev]" vllm --torch-backend=auto
"$ROOT/.venv/bin/python" -c "import torch, vllm; print('torch', torch.__version__, 'cuda', torch.version.cuda, 'vllm', vllm.__version__)"
echo "Setup done. For gated Llama: log in with your own HF token, then run scripts/serve_vllm.sh in tmux."
