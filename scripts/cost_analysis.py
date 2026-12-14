"""Inference cost per condition, measured exactly by replaying cached rollouts (no model calls).

Every cached response stores the server's token usage, so replaying a rollout against the cache
recovers the prompt/completion tokens of every planner call and every parser call. A cache miss
aborts that episode (it is then reported as missing), so nothing is ever sent to a server.

    python scripts/cost_analysis.py --models qwen35_9b,gemma4_12b --cache ../cache --limit 150
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

from p2f.eval.episode import run_rollout
from p2f.llm.backend import make_llm
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import BaseScenario, Variant

ROOT = Path(__file__).resolve().parents[1]
CONDS = ["raw_history", "speech_act_prompt", "tagged_memory", "evu_prompt", "coop_rules_prompt", "ours",
         "ours_notype"]


class Miss(Exception):
    pass


class CacheOnly:
    """Wraps an OpenAICompatLLM: serves cache hits, raises on a miss, and tallies usage by call tag."""

    def __init__(self, llm, tally):
        self.llm, self.tally = llm, tally

    def __getattr__(self, k):
        return getattr(self.llm, k)

    def chat_json(self, messages, schema, *, max_tokens=300, tag=""):
        hit = self.llm.cache.get(self.llm._key(messages, schema, max_tokens))
        if hit is None:
            raise Miss(tag)
        out = json.loads(hit)
        u = out.get("_usage") or {}
        t = self.tally[tag or "other"]
        t["calls"] += 1
        t["prompt"] += u.get("prompt") or 0
        t["completion"] += u.get("completion") or 0
        return out


def main() -> None:
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "--macros":  # rebuild macros from a saved cost.json
        write_macros(json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[2]).with_name("cost_macros.tex"))
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="qwen35_9b,gemma4_12b")
    ap.add_argument("--cache", default="../cache")
    ap.add_argument("--limit", type=int, default=150)
    ap.add_argument("--out", default=str(ROOT / "paper/acl/generated/cost.json"))
    args = ap.parse_args()
    bases = {b.id: b for b in load_jsonl(ROOT / "data/scenarios/bases.jsonl", BaseScenario)}
    variants = [v for v in load_jsonl(ROOT / "data/scenarios/variants.jsonl", Variant) if v.split == "test"]
    # same reproducible sample as the rollout runs (run_experiment --limit uses Random(0).sample)
    variants = random.Random(0).sample(variants, min(300, len(variants)))[: args.limit]
    res = {}
    for m in args.models.split(","):
        llm = make_llm(m, "http://127.0.0.1:9/v1", args.cache)
        res[m] = {}
        for c in CONDS:
            tally = defaultdict(lambda: defaultdict(int))
            ok = miss = 0
            for v in variants:
                t1 = defaultdict(lambda: defaultdict(int))
                try:
                    run_rollout(bases[v.base_id], v, c, CacheOnly(llm, t1))
                except Miss:
                    miss += 1
                    continue
                ok += 1
                for tag, d in t1.items():
                    for k, x in d.items():
                        tally[tag][k] += x
            per = {tag: {k: x / max(ok, 1) for k, x in d.items()} for tag, d in tally.items()}
            res[m][c] = {"episodes": ok, "missing": miss, "per_episode": per}
            tot = {k: sum(d.get(k, 0) for d in per.values()) for k in ("calls", "prompt", "completion")}
            print(f"{m:12s} {c:18s} n={ok:3d} miss={miss:3d}  calls/ep={tot['calls']:.1f}  "
                  f"prompt tok/ep={tot['prompt']:.0f}  completion tok/ep={tot['completion']:.0f}  "
                  f"parse calls/ep={per.get('parse', {}).get('calls', 0):.1f}")
    Path(args.out).write_text(json.dumps(res, indent=1))
    write_macros(res, Path(args.out).with_name("cost_macros.tex"))
    print("wrote", args.out)


def write_macros(res: dict, path: Path) -> None:
    tag = {"qwen35_9b": "Qwen", "gemma4_12b": "Gemma"}
    ct = {"raw_history": "Raw", "speech_act_prompt": "Sap", "tagged_memory": "Tag", "evu_prompt": "Evu",
          "coop_rules_prompt": "Coop", "ours": "Ours", "ours_notype": "NoType"}
    mac = {}
    for m, d in res.items():
        tot = {c: {k: sum(t.get(k, 0) for t in v["per_episode"].values()) for k in ("calls", "prompt", "completion")}
               for c, v in d.items()}
        for c, t in tot.items():
            mac[f"Cost{ct[c]}{tag.get(m, m)}Prompt"] = f"{t['prompt']:,.0f}"
            mac[f"Cost{ct[c]}{tag.get(m, m)}Calls"] = f"{t['calls']:.1f}"
        mac[f"CostRatio{tag.get(m, m)}"] = f"{tot['ours']['prompt'] / tot['raw_history']['prompt']:.1f}"
        mac[f"CostParse{tag.get(m, m)}"] = f"{d['ours']['per_episode'].get('parse', {}).get('calls', 0):.1f}"
    path.write_text("".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in mac.items()))


if __name__ == "__main__":
    main()
