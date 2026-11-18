#!/usr/bin/env bash
# Stage 2 feasibility: install LLawCo's PARTNR/Habitat-LLM stack on a DL machine, CPU-only torch
# (torch 2.4 has no sm_120 kernels; PARTNR skills support device=cpu; rendering uses headless EGL).
# Follows merlresearch/llawco LLawCo_partnr/INSTALLATION.md, with micromamba on scratch (no sudo/conda).
set -euo pipefail
ROOT=${ROOT:-/mnt/brain5/scratch/$USER/cse595_project/stage2}
mkdir -p "$ROOT/bin" && cd "$ROOT"
export MAMBA_ROOT_PREFIX="$ROOT/mamba" OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 PIP_CACHE_DIR="$ROOT/pip-cache"
[ -x bin/micromamba ] || curl -Ls https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xj -C "$ROOT" bin/micromamba
MM="$ROOT/bin/micromamba"
[ -d llawco ] || git clone --recursive https://github.com/merlresearch/llawco.git
cd llawco/LLawCo_partnr
if [ ! -d third_party/habitat-lab ]; then
  mkdir -p third_party
  git clone https://github.com/facebookresearch/habitat-lab third_party/habitat-lab
  git clone https://github.com/jimmytyyang/semantic_exploration third_party/semantic_exploration
  git clone https://github.com/MatthewChang/transformers-CFG third_party/transformers-CFG
fi
"$MM" env list | grep -q habitat-llm || "$MM" create -y -n habitat-llm -c conda-forge python=3.9.2 cmake=3.14.0
"$MM" install -y -n habitat-llm -c pytorch -c conda-forge pytorch==2.4.1 torchvision==0.19.1 torchaudio==2.4.1 cpuonly
"$MM" install -y -n habitat-llm -c conda-forge -c aihabitat habitat-sim=0.3.3 withbullet headless
RUN="$MM run -n habitat-llm"
$RUN pip install -e ./third_party/habitat-lab/habitat-lab -e ./third_party/habitat-lab/habitat-baselines \
  -e ./third_party/transformers-CFG
$RUN pip install -r requirements.txt
$RUN pip install -e .
$RUN python -c "import habitat_sim, habitat, habitat_llm; print('habitat-sim', habitat_sim.__version__, 'OK')"
# Data (~21 GB, ungated)
mkdir -p data/versioned_data data/datasets
$RUN python -m habitat_sim.utils.datasets_download --uids rearrange_task_assets hab_spot_arm hab3-episodes \
  habitat_humanoids --data-path data/ --no-replace --no-prune
[ -d data/objects_ovmm ] || git clone https://huggingface.co/datasets/ai-habitat/OVMM_objects data/objects_ovmm --recursive
[ -d data/versioned_data/hssd-hab ] || git clone -b partnr https://huggingface.co/datasets/hssd/hssd-hab data/versioned_data/hssd-hab
(cd data/versioned_data/hssd-hab && git lfs pull)
[ -e data/hssd-hab ] || ln -s versioned_data/hssd-hab data/hssd-hab
[ -d data/versioned_data/partnr_episodes ] || git clone https://huggingface.co/datasets/ai-habitat/partnr_episodes data/versioned_data/partnr_episodes
(cd data/versioned_data/partnr_episodes && git lfs pull)
[ -e data/datasets/partnr_episodes ] || ln -s ../versioned_data/partnr_episodes data/datasets/partnr_episodes
[ -e data/models ] || ln -s versioned_data/partnr_episodes/checkpoints data/models
echo "STAGE2 SETUP DONE"
