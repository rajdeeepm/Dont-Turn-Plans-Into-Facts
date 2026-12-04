"""Pilots of roadmap Stages 2-3 (docs/roadmap/pilot_plan.md), analysis fixed before results.

    python3 analyze_pilot.py <results dir> <model> <base condition> [<other> ...]
Each condition X has runs X and X2 (for '_t' / '_o' conditions: 'full_t' and 'full2_t'). Per episode the two runs are
averaged (a missing or crashed episode counts as a failure). Reports, per condition: success, progress, termination
reasons, share of runs with a loop of 10+ identical actions, delivered message lines, cut-offs, no-usable-action answers;
then each condition minus the base with a 95% bootstrap range over episodes. 30 episodes: pilot only.
"""
import collections
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from episode_log import episodes, facts  # noqa: E402

root, model, conds = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
ALL = [str(i) for i in range(2, 32)]


def run2(c):
    base = c.split("_")[0]
    return c.replace(base, base + "2", 1)


def read(cond):
    out = {}
    for f in (root / model / cond).glob("*/run.log"):
        for e in episodes(f.read_text(errors="replace")):
            out[str(e["episode"])] = facts(e)
    return out


def boot(d, n=10000):
    r = np.random.default_rng(0).integers(0, len(d), (n, len(d)))
    lo, hi = np.percentile(d[r].mean(1), [2.5, 97.5])
    v = "better" if lo > 0 else "worse" if hi < 0 else "no clear difference"
    return f"{100 * d.mean():+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}] {v}"


data = {c: [read(c), read(run2(c))] for c in conds}
ids = None
for c in conds:  # positions in the file are 2..31; ids are whatever episode_ids those positions hold
    got = set().union(*[set(r) for r in data[c]])
    ids = got if ids is None else ids | got
ids = sorted(ids)
succ = {c: np.array([np.mean([r.get(i, {}).get("task_state_success", 0) or 0 for r in data[c]]) for i in ids]) for c in conds}
print(f"# Pilot {root.name} {model}: {len(ids)} episodes, conditions {conds}\n")
print("| condition | finished (run 1/2) | success % | progress % | loop10 % | endings | delivered lines/ep | cut-offs/ep | no action/ep |")
print("|---|---|---|---|---|---|---|---|---|")
for c in conds:
    rs = [x for r in data[c] for x in r.values()]
    end = collections.Counter(x["end"] for x in rs)
    m = lambda k: np.mean([x.get(k, 0) or 0 for x in rs]) if rs else float("nan")  # noqa: E731
    print(f"| {c} | {len(data[c][0])}/{len(data[c][1])} | {100 * succ[c].mean():.1f} | {100 * m('task_percent_complete'):.1f} | "
          f"{100 * m('loop10'):.1f} | {dict(end)} | {m('delivered_lines'):.1f} | {m('llm_cut_off'):.2f} | {m('no_action'):.2f} |")
print("\n| comparison | success difference (points) [95% range] |\n|---|---|")
for c in conds[1:]:
    print(f"| {c} minus {conds[0]} | {boot(succ[c] - succ[conds[0]])} |")
