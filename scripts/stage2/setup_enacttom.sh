#!/usr/bin/env bash
# Embodied validation (Stage 2b): EnactToM (UCSB-AI/EnactTom), following docs/installation.md, with
# micromamba on scratch (no sudo), CPU-only torch 2.4.1 (no sm_120 kernels), and Habitat assets reused
# from the PARTNR install (same HSSD `partnr` branch, OVMM objects, Spot robot) via symlinks.
set -euo pipefail
ROOT=${ROOT:-/mnt/brain5/scratch/$USER/cse595_project}
S2=$ROOT/stage2; E=$ROOT/stage2b/EnactTom
export MAMBA_ROOT_PREFIX="$S2/mamba" PIP_CACHE_DIR="$ROOT/pip-cache" OMP_NUM_THREADS=6 MKL_NUM_THREADS=6
MM="$S2/bin/micromamba"
cd "$E"
"$MM" env list | grep -q enacttom-habitat || "$MM" create -y -n enacttom-habitat -c conda-forge python=3.9.2 cmake=3.14.0
"$MM" install -y -n enacttom-habitat -c pytorch -c conda-forge pytorch==2.4.1 torchvision==0.19.1 torchaudio==2.4.1 cpuonly "mkl<2025" "intel-openmp<2025"
"$MM" install -y -n enacttom-habitat -c conda-forge -c aihabitat habitat-sim=0.3.3 withbullet headless
RUN="$MM run -n enacttom-habitat"
C=094d6be2f9d057e4781a68ae792132895fd4d3d0
$RUN python -m pip install "git+https://github.com/facebookresearch/habitat-lab.git@${C}#subdirectory=habitat-lab"
$RUN python -m pip install "git+https://github.com/facebookresearch/habitat-lab.git@${C}#subdirectory=habitat-baselines"
$RUN python -m pip install pillow==10.4.0 numpy-quaternion==2023.0.4 matplotlib==3.6.3 opencv-python==4.10.0.82 \
  openai==2.24.0 pandas pytest unified-planning==1.3.0 up-fast-downward==0.5.2
$RUN python -m pip install -e . --no-deps
# Assets: reuse the PARTNR downloads.
P=$S2/llawco/LLawCo_partnr/data
mkdir -p data/versioned_data data/datasets/enacttom_episodes/v0_0
for d in objects_ovmm robots objects; do [ -e data/$d ] || ln -s "$P/$d" data/$d; done
[ -e data/versioned_data/hssd-hab ] || ln -s "$P/versioned_data/hssd-hab" data/versioned_data/hssd-hab
ln -sfn versioned_data/hssd-hab data/hssd-hab
[ -e data/datasets/enacttom_episodes/v0_0/train_2k.json.gz ] || \
  ln -s "$P/versioned_data/partnr_episodes/v0_0/train_2k.json.gz" data/datasets/enacttom_episodes/v0_0/train_2k.json.gz
[ -e data/datasets/rearrange_pick ] || ln -s "$P/datasets/rearrange_pick" data/datasets/rearrange_pick 2>/dev/null || true
# The 300 public benchmark tasks.
[ -d data/enact_tom_300_public ] || git clone https://huggingface.co/datasets/ucsbai/enact_tom_300_public data/enact_tom_300_public
test -f data/hssd-hab/hssd-hab-partnr.scene_dataset_config.json
test -d data/objects_ovmm/train_val/hssd/configs/objects
test -f data/robots/hab_spot_arm/urdf/hab_spot_arm.urdf
$RUN python -c "import habitat_sim, habitat, habitat_llm; print('enacttom habitat env OK', habitat_sim.__version__)"
echo "ENACTTOM SETUP DONE"
