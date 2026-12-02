"""Harvest the naturally generated negotiation messages from PARTNR-Dialog traces (raw condition only, so no
message was shaped by any of our interventions), for the natural-dialogue annotation benchmark.

Traces: <results>/<model>/raw/<chunk>/results/<dataset>/traces/<agent>/trace-episode_<e>_0-<agent>.txt
Each agent's trace shows the dialogue as  Step N, <role>:""<text>""  lines after a "New dialogue" marker. The role
label there is the READER's perspective (agent 0's trace labels every message "task giver", agent 1's "task
receiver"), not the speaker, and the same message appears in both traces at different steps. The speaker is the
agent whose own Talk[...] action produced the text; messages are de-duplicated on (model, episode, text), keeping
the earliest step.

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


def _key(t: str) -> str:
    return " ".join(t.strip().strip('"').strip().lower().split())


def harvest(root: Path) -> list[dict]:
    eps: dict = {}
    for f in sorted(root.glob("*/raw/*/results/*/traces/*/trace-episode_*.txt")):
        m = TRACE.search(f.name)
        if m:
            eps.setdefault((f.parts[len(root.parts)], int(m.group(1))), {})[int(m.group(2))] = f
    out = []
    for (model, ep), traces in sorted(eps.items()):
        texts = {a: p.read_text(errors="replace") for a, p in traces.items()}
        said = {a: {_key(x) for x in re.findall(r'Talk\[(.*?)\]', t, re.S)} for a, t in texts.items()}
        task = next((TASK.search(t).group(1).strip() for t in texts.values() if TASK.search(t)), "")
        first: dict = {}
        for a, t in texts.items():
            for step, _role, msg in MSG.findall(t):
                msg = msg.strip().strip('"').strip()
                k = _key(msg)
                if not msg or k.rstrip(".") in FILLER:
                    continue
                if k not in first or int(step) < first[k]["step"]:
                    spk = [x for x, ss in said.items() if k in ss]
                    first[k] = {"model": model, "episode": ep, "step": int(step), "text": msg, "task": task,
                                "role": ("Agent A" if spk == [0] else "Agent B" if spk == [1] else "Agent ?")}
        out += sorted(first.values(), key=lambda r: r["step"])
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
        if r["role"] != "Agent ?":  # only messages whose speaker is known are labeled (they remain context)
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
        items.append({"id": f"m{i + 1:03d}", "source": {k: r[k] for k in ("model", "episode", "step", "role")},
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
