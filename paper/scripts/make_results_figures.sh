#!/usr/bin/env bash
# Rebuild every results figure from raw outputs -> paper/acl/figures/results/
#   bash paper/scripts/make_results_figures.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
[ -f outputs/qwen35_9b/rollouts.jsonl ] || bash scripts/unpack_results.sh
PY=${PYTHON:-$( [ -x .venv/bin/python ] && echo .venv/bin/python || echo python )}
for s in results_1_qa_panel_table results_2_failure_sources results_2b_belief_ceiling results_3_success_delta; do
  echo "== $s"
  "$PY" "paper/scripts/$s.py"
done
