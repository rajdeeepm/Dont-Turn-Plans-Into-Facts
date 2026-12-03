#!/usr/bin/env bash
# Unpack the raw model outputs (about 350 MB) into outputs/ and data/natural/. Existing files are never overwritten.
set -euo pipefail
cd "$(dirname "$0")/.."
(cd results && shasum -a 256 -c raw_results.sha256)
tar -xJf results/raw_results.tar.xz --keep-old-files 2>/dev/null || tar -xJkf results/raw_results.tar.xz
echo "done: outputs/ and data/natural/"
