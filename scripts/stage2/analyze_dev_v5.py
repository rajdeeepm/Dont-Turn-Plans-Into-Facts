"""v5 dev round (val_mini episodes 150+; never the test episodes): paired comparison of raw / ours (v4) /
ours2 (v5.1) / check (generic reminder at the same decision points) per planner.

On the DL box:
    P2F_RESULTS=$PWD/stage2/results_dialog_dev P2F_CONDS=raw,ours,ours2,check \
        python3 repo/scripts/stage2/partnr_dialog_failures.py qwen35_9b gemma4_e4b qwen35_4b > /tmp/dev_fail.json
Locally:
    .venv/bin/python scripts/stage2/analyze_dev_v5.py dev_fail.json
"""

from __future__ import annotations

import json
import sys

import numpy as np

CONDS = ["raw", "raw2", "ours", "ours2", "gate", "check", "oracle", "ours3", "gate3", "oracle3"]  # those present are used
PAIRS = [("raw2", "raw"), ("ours2", "raw"), ("gate", "raw"), ("oracle", "raw"), ("check", "raw"),
         ("ours2", "check"), ("gate", "check"), ("oracle", "ours2"),
         ("ours3", "raw"), ("gate3", "raw"), ("oracle3", "raw"), ("ours3", "raw2"), ("gate3", "raw2"),
         ("gate3", "check"), ("ours3", "check"), ("oracle3", "gate3")]


def boot(d: np.ndarray, n: int = 5000, seed: int = 0) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    m = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    return d.mean(), np.percentile(m, 2.5), np.percentile(m, 97.5)


def main(path: str) -> None:
    res = json.load(open(path))
    models = sorted({k.split("/")[0] for k in res})
    pooled: dict = {}
    for m in models:
        eps = {c: res[f"{m}/{c}"] for c in CONDS if res.get(f"{m}/{c}")}
        common = sorted(set.intersection(*[set(v) for v in eps.values()]))
        if not common:
            print(f"{m}: no common episodes yet")
            continue
        print(f"\n{m}: {len(common)} paired episodes")
        print(f"{'cond':6s} {'succ':>6s} {'cap':>5s} {'early':>6s} {'crash':>6s} {'calls':>6s}")
        succ = {}
        for c in eps:
            rs = [eps[c][e] for e in common]
            succ[c] = np.array([r["kind"] == "success" for r in rs], float)
            pooled.setdefault(c, []).extend(succ[c])
            k = lambda x: sum(r["kind"] == x for r in rs)
            calls = np.mean([r.get("llm_calls", 0) for r in rs])
            print(f"{c:6s} {succ[c].mean():6.1%} {k('cap'):5d} {k('early'):6d} {k('crashed'):6d} {calls:6.1f}")
        for a, b in PAIRS:
            if a in succ and b in succ:
                mu, lo, hi = boot(succ[a] - succ[b])
                print(f"  {a}-{b}: {mu:+.3f} [{lo:+.3f}, {hi:+.3f}]")
    if len(models) > 1:
        print("\npooled (episode-level, all planners):")
        P = {c: np.array(v) for c, v in pooled.items()}
        for a, b in PAIRS:
            if a not in P or b not in P or len(P[a]) != len(P[b]):
                continue
            mu, lo, hi = boot(P[a] - P[b])
            print(f"  {a}-{b}: {mu:+.3f} [{lo:+.3f}, {hi:+.3f}]  (n={len(P[a])})")


if __name__ == "__main__":
    main(sys.argv[1])
