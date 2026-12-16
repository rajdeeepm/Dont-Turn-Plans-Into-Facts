#!/usr/bin/env bash
# Pair the 9B evaluated robot with an already-served 4B partner on p2f_dev.
# Usage: partner_weak.sh <gpu> <9B port> <4B base URL> <out dir name> [thinking 0|1]
set -eu -o pipefail
if [ "$#" -lt 4 ] || [ "$#" -gt 5 ]; then
  echo "Usage: $0 <gpu> <9B port> <4B base URL> <out dir name> [thinking 0|1]" >&2
  exit 2
fi
unset P2F_SCRIPTED_PARTNER P2F_PARTNER_OUTCOMES P2F_MODEL_AGENT0 P2F_BASE_URL_AGENT0
export P2F_MODEL_AGENT1="${P2F_MODEL_AGENT1:-Qwen/Qwen3.5-4B}" P2F_BASE_URL_AGENT1="$3"
exec bash "$(dirname "$0")/pilot.sh" "$1" "$2" qwen35_9b_weak_partner Qwen/Qwen3.5-9B '' "$4" raw,raw2 "${5:-0}"
