"""Harvest the naturally generated negotiation messages from PARTNR-Dialog traces (raw condition only, so no
message was shaped by any of our interventions), for the natural-dialogue annotation benchmark.

Traces: <results>/<model>/raw/<chunk>/results/<dataset>/traces/<agent>/trace-episode_<e>_0-<agent>.txt
Each agent's trace shows the dialogue as  Step N, <role>:""<text>""  lines after a "New dialogue" marker; the same
message appears in both agents' traces, so messages are de-duplicated on (model, episode, step, text).

On the DL box:
    python3 repo/scripts/stage2/extract_dialogue.py stage2/results_dialog > /tmp/rajdeepm_dialogue.jsonl
Then locally (stratified sample, one item per message with its preceding dialogue as context):
    .venv/bin/python scripts/stage2/extract_dialogue.py --sample 300 dialogue.jsonl > annotations/natural_items.jsonl
"""

from __future__ import annotations

import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

MSG = re.compile(r'Step (\d+), ([a-z ]+?):""(.*?)""(?=\s|$)', re.S)
TRACE = re.compile(r"trace-episode_(\d+)_\d+-(\d+)\.txt$")
FILLER = {"i am listening", "i'm listening"}
TASK = re.compile(r"^(?:Task|Instruction)\s*:\s*(.+)$", re.M)


def harvest(root: Path) -> list[dict]:
    seen, out = set(), []
    for f in sorted(root.glob("*/raw/*/results/*/traces/*/trace-episode_*.txt")):
        model = f.parts[len(root.parts)]
        m = TRACE.search(f.name)
        if not m:
            continue
        ep, agent = int(m.group(1)), int(m.group(2))
        text = f.read_text(errors="replace")
        task = (TASK.search(text).group(1).strip() if TASK.search(text) else "")
        for step, role, msg in MSG.findall(text):
            msg = msg.strip().strip('"').strip()
            if not msg or msg.lower().rstrip(".") in FILLER:
                continue
            key = (model, ep, int(step), msg)
            if key in seen:
                continue
            seen.add(key)
            out.append({"model": model, "episode": ep, "step": int(step), "role": role.strip(), "text": msg,
                        "trace_agent": agent, "task": task})
    return out


def sample(rows: list[dict], n: int, seed: int = 0) -> list[dict]:
    """Stratified by model; each item carries the earlier messages of its episode as context."""
    by_ep = defaultdict(list)
    for r in rows:
        by_ep[(r["model"], r["episode"])].append(r)
    for v in by_ep.values():
        v.sort(key=lambda r: r["step"])
    by_model = defaultdict(list)
    for r in rows:
        by_model[r["model"]].append(r)
    rng = random.Random(seed)
    k = max(1, n // max(1, len(by_model)))
    picked = []
    for m in sorted(by_model):
        pool = by_model[m]
        picked += rng.sample(pool, min(k, len(pool)))
    rng.shuffle(picked)
    items = []
    for i, r in enumerate(picked[:n]):
        ctx = [x for x in by_ep[(r["model"], r["episode"])] if x["step"] < r["step"]]
        items.append({"id": f"n{i + 1:03d}", "source": {k: r[k] for k in ("model", "episode", "step", "role")},
                      "task": r["task"], "context": [{"role": x["role"], "text": x["text"]} for x in ctx[-4:]],
                      "message": r["text"], "speaker": r["role"]})
    return items


def main() -> None:
    if len(sys.argv) >= 4 and sys.argv[1] == "--sample":
        rows = [json.loads(l) for l in Path(sys.argv[3]).read_text().splitlines() if l.strip()]
        for it in sample(rows, int(sys.argv[2])):
            print(json.dumps(it))
        return
    for r in harvest(Path(sys.argv[1])):
        print(json.dumps(r))


if __name__ == "__main__":
    main()
