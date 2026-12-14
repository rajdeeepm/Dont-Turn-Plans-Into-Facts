"""Pilots of roadmap Stages 2-3 (docs/roadmap/pilot_plan.md); analysis fixed before results (revised after review 02).

    python3 analyze_pilot.py table <results dir> <model> <base cond> [<cond> ...]
    python3 analyze_pilot.py interaction <dir thinking off> <dir thinking on> <model> <cond A> <cond B>
Episodes: the 30 frozen ids at p2f_dev positions 2-31 (data/partnr_splits.json), never the ids that happen to be in the
logs. Each condition X has runs X and X2 ('full_t' -> 'full2_t'). Per episode the two runs are averaged. A run with no
metrics block (crash, timeout, not started) is an INFRASTRUCTURE failure: counted and reported separately, and the
success table is also given with those runs scored as task failures. Differences: paired, 95% bootstrap over episodes
within model; also per scene. 30 episodes in 3 scenes: exploratory, labeled "pilot".
"""
import collections
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from episode_log import episodes, facts  # noqa: E402

SPLITS = json.loads((Path(__file__).resolve().parents[2] / "data/partnr_splits.json").read_text())["splits"]["p2f_dev"]
POS = {str(eid): (pos, scene) for pos, eid, scene in SPLITS["episodes"]}
IDS = [eid for pos, eid, scene in SPLITS["episodes"] if 2 <= pos <= 31]
SCENE = {eid: POS[eid][1] for eid in IDS}


def run2(c):
    base = c.split("_")[0]
    return c.replace(base, base + "2", 1)


def read(root, model, cond):
    out = {}
    for f in (root / model / cond).glob("*/run.log"):
        for e in episodes(f.read_text(errors="replace")):
            fx = facts(e)
            if str(e["episode"]) in out:
                print(f"WARNING duplicate episode {e['episode']} in {cond}")
            out[str(e["episode"])] = fx
    return out


def per_episode(root, model, cond):
    runs = [read(root, model, cond), read(root, model, run2(cond))]
    s = np.array([np.mean([(r.get(i) or {}).get("task_state_success", 0) or 0 for r in runs]) for i in IDS])
    infra = sum(1 for r in runs for i in IDS if i not in r or r[i]["end"] in ("unfinished", "crashed"))
    return s, runs, infra


def bootstrap_mean(d, n=10000):
    """Mean and percentile interval, with one input value per episode."""
    r = np.random.default_rng(0).integers(0, len(d), (n, len(d)))
    lo, hi = np.percentile(d[r].mean(1), [2.5, 97.5])
    return d.mean(), lo, hi


def boot(d, n=10000):
    mean, lo, hi = bootstrap_mean(d, n)
    v = "better" if lo > 0 else "worse" if hi < 0 else "no clear difference"
    return f"{100 * mean:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}] {v}"


def by_scene(d):
    return ", ".join(f"{sc[-8:]}: {100 * np.mean([x for x, i in zip(d, IDS) if SCENE[i] == sc]):+.0f}"
                     for sc in sorted(set(SCENE.values())))


def table(root, model, conds):
    data = {c: per_episode(root, model, c) for c in conds}
    print(f"# Pilot {root.name} / {model}: {len(IDS)} frozen episodes in {len(set(SCENE.values()))} scenes\n")
    print("| condition | infra failures (of 60 runs) | success % | progress % | loop10 % | endings | delivered lines/ep | "
          "cut-offs/ep | no action/ep |\n|---|---|---|---|---|---|---|---|---|")
    for c in conds:
        s, runs, infra = data[c]
        rs = [r[i] for r in runs for i in IDS if i in r]
        m = lambda k: np.mean([x.get(k, 0) or 0 for x in rs]) if rs else float("nan")  # noqa: E731
        end = collections.Counter(x["end"] for x in rs)
        print(f"| {c} | {infra} | {100 * s.mean():.1f} | {100 * m('task_percent_complete'):.1f} | {100 * m('loop10'):.1f} | "
              f"{dict(end)} | {m('delivered_lines'):.1f} | {m('llm_cut_off'):.2f} | {m('no_action'):.2f} |")
    print("\n| comparison | success difference, points [95% range] | by scene |\n|---|---|---|")
    for c in conds[1:]:
        d = data[c][0] - data[conds[0]][0]
        print(f"| {c} minus {conds[0]} | {boot(d)} | {by_scene(d)} |")


def interaction(off, on, model, a, b):
    d_off = per_episode(off, model, a)[0] - per_episode(off, model, b)[0]
    d_on = per_episode(on, model, a)[0] - per_episode(on, model, b)[0]
    print(f"# {model}: ({a} - {b}) with thinking on minus with thinking off (pilot)\n")
    print(f"- thinking off: {boot(d_off)}\n- thinking on: {boot(d_on)}\n- interaction: {boot(d_on - d_off)}")


if __name__ == "__main__":
    if sys.argv[1] == "table":
        table(Path(sys.argv[2]), sys.argv[3], sys.argv[4:])
    else:
        interaction(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5], sys.argv[6])
