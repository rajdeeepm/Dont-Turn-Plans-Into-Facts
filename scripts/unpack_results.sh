#!/usr/bin/env bash
# Unpack raw model outputs, older result versions (.bak) and tracker training data. Existing files are never overwritten.
set -euo pipefail
cd "$(dirname "$0")/.."
(cd results && shasum -a 256 -c raw_results.sha256)
for a in results/raw_results.tar.xz results/extra_results.tar.xz results/thinking_full.tar.xz; do tar -xJkf "$a" 2>/dev/null || true; done
for a in results/raw_results.tar.xz results/extra_results.tar.xz results/thinking_full.tar.xz; do
  tar -tJf "$a" | grep -v '/$' | while read -r f; do [ -e "$f" ] || { echo "MISSING $f"; exit 1; }; done
done
mkdir -p outputs/robot_full && tar -xJkf results/robot_full.tar.xz -C outputs/robot_full 2>/dev/null || true
echo "done: outputs/, data/natural/ and data/tracker/"
