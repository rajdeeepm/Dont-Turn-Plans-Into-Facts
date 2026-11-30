"""Why PARTNR-Dialog episodes fail, per model x condition (runs on the DL box over stage2/results_dialog).

Each episode is classified from planner_demo's per-episode metrics block:
  success   task_state_success == 1
  crashed   the planner raised on the model's own output (malformed action, unknown node) -> skipped
  cap       an agent used up its replanning budget (replanning_count_k >= CAP) without finishing
  early     both agents stopped (Done) under the budget with the task incomplete: a premature "done",
            i.e. an agent acted as if its own or its partner's remaining work were finished
Also: sim steps, LLM calls (replanning counts) and Talk messages per episode, to see whether a condition
costs extra steps (re-verification, waiting on the partner) on episodes it still solves.

    python3 repo/scripts/stage2/partnr_dialog_failures.py qwen35_4b gemma4_e4b ...  > failures.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import os

# P2F_RESULTS / P2F_CONDS select another results tree / condition list (e.g. the v5 dev round)
ROOT = Path(os.environ.get("P2F_RESULTS", "/mnt/brain5/scratch/rajdeepm/cse595_project/stage2/results_dialog"))
CONDS = os.environ.get("P2F_CONDS", "raw,prompt,ours").split(",")
ANSI = re.compile(r"\x1b\[[0-9;]*m")
EP = re.compile(r"^Episode (\d+)$")
MET = re.compile(r"^Metrics For Run 0 Episode (\d+):")
KV = re.compile(r"^(task_state_success|task_percent_complete|sim_step_count|replanning_count_\d): ([0-9.]+)")
SKIP = re.compile(r"Skipping evaluating episode: (\d+)")
TALK = re.compile(r"Now Executing: .*\('Talk'")
CAP = 50  # roco_comm.yaml replanning_threshold; the counter reads 51 when the budget ran out


def parse(text: str) -> dict[int, dict]:
    out, cur, talks = {}, None, 0
    for line in ANSI.sub("", text).splitlines():
        m = EP.match(line.strip())
        if m:
            cur, talks = int(m.group(1)), 0
            continue
        if TALK.search(line):
            talks += 1
        m = SKIP.search(line)
        if m:
            out[int(m.group(1))] = {"kind": "crashed", "talks": talks}
            continue
        m = MET.match(line)
        if m:
            cur = int(m.group(1))
            out[cur] = {"talks": talks}
            continue
        if line.startswith("Metrics For Run 0:") or line.startswith("Metrics Across"):
            cur = None  # chunk-level aggregates follow; they must not overwrite the last episode
            continue
        m = KV.match(line)
        if m and cur in out:
            out[cur][m.group(1)] = float(m.group(2))
    for r in out.values():
        if r.get("kind"):
            continue
        rc = [v for k, v in r.items() if k.startswith("replanning_count_")]
        r["llm_calls"] = sum(rc)
        r["kind"] = ("success" if r.get("task_state_success") == 1 else
                     "cap" if rc and max(rc) > CAP else "early")
    return out


def main() -> None:
    res = {}
    for m in sys.argv[1:]:
        for cond in CONDS:
            eps = {}
            for log in sorted((ROOT / m / cond).glob("*/run.log")):
                eps.update(parse(log.read_text(errors="replace")))
            res[f"{m}/{cond}"] = eps
    json.dump(res, sys.stdout)


if __name__ == "__main__":
    main()
