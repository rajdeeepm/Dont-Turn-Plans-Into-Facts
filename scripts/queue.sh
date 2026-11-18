#!/usr/bin/env bash
# Run a sequence of experiment jobs for one model against its vLLM server (resumable).
#   bash scripts/queue.sh <model> <port> "<job1>" "<job2>" ...
# Each job is the extra argument string for run_experiment.py, e.g. "--mode probes --split dev".
set -uo pipefail
MODEL=$1; PORT=$2; shift 2
ROOT=${ROOT:-/mnt/brain5/scratch/$USER/cse595_project}
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6
cd "$ROOT/repo"
until curl -s -o /dev/null -w "%{http_code}" "127.0.0.1:$PORT/v1/models" | grep -q 200; do sleep 15; done
echo "[$(date)] server on $PORT ready"
for job in "$@"; do
  echo "[$(date)] START $MODEL $job"
  ../.venv/bin/python scripts/run_experiment.py --model "$MODEL" --base-url "http://127.0.0.1:$PORT/v1" \
    --out ../outputs --cache ../cache --workers ${WORKERS:-96} $job
  echo "[$(date)] END $MODEL $job (exit $?)"
done
echo "[$(date)] QUEUE DONE"
