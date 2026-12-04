"""Full robot method, as planned in docs/handoff/07_FULL_ROBOT_PLAN.md. Written before any scored result was read.

    python3 scripts/stage2/analyze_full.py <results dir> <first episode> <end episode> > out.md   (reads <dir>/<model>/<cond>/*/run.log)
Two runs per method are averaged per episode (crashed or missing = failure). 95% ranges: bootstrap over episodes within model.
"""
import re
import sys
from pathlib import Path

import numpy as np

root, lo, hi = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
CAP = 50  # more than this many replans by any robot = ran out of budget (roco_comm.yaml replanning_threshold)
MODELS = ["qwen35_9b", "gemma4_12b"]
METHODS = {"plain": ("raw", "raw2"), "full": ("full", "full2"), "advice": ("advice", "advice2"), "evu": ("evu", "evu2")}


def read(m, cond):
    out, done = {}, set()
    for f in sorted((root / m / cond).glob("*/run.log")):
        text = re.sub(r"\x1b\[[0-9;]*m", "", f.read_text(errors="replace"))
        cur = None
        for line in text.splitlines():
            s = re.search(r"Skipping evaluating episode: (\d+)", line)
            e = re.search(r"Metrics For Run 0 Episode (\d+):", line)
            if s:
                out[int(s[1])] = {"crash": 1.0, "task_state_success": 0.0}
                cur = None
            elif e:
                cur = int(e[1])
                out[cur] = {"crash": 0.0}
            elif line.startswith("Metrics For Run 0:") or line.startswith("Metrics Across"):
                cur = None
            elif cur is not None:
                k = re.match(r"(task_percent_complete|task_state_success|replanning_count_[01]): ([0-9.]+)", line)
                if k:
                    out[cur][k[1]] = float(k[2])
    return {i: v for i, v in out.items() if lo <= i < hi}


D = {m: {k: [read(m, c) for c in cs] for k, cs in METHODS.items()} for m in MODELS}


def arr(m, k, f):
    """One value per episode: mean over the two runs."""
    return np.array([np.mean([f(r.get(i, {})) for r in D[m][k]]) for i in range(lo, hi)])


succ = lambda e: e.get("task_state_success", 0.0)  # noqa: E731
prog = lambda e: e.get("task_percent_complete", 0.0)  # noqa: E731
capf = lambda e: float(succ(e) < 1 and max(e.get("replanning_count_0", 0), e.get("replanning_count_1", 0)) > CAP)  # noqa: E731
early = lambda e: float(bool(e) and not e.get("crash") and succ(e) < 1 and not capf(e))  # noqa: E731


def diff(ms, a, b, f=succ, n=10000):
    rng = np.random.default_rng(0)
    ds = [arr(m, a, f) - arr(m, b, f) for m in ms]
    mid = np.mean([x.mean() for x in ds])
    bs = np.mean([x[rng.integers(0, len(x), (n, len(x)))].mean(1) for x in ds], axis=0)
    l, h = np.percentile(bs, [2.5, 97.5])
    v = "WIN" if l > 0 else "LOSS" if h < 0 else "no clear difference"
    return f"{100 * mid:+.1f} [{100 * l:+.1f}, {100 * h:+.1f}] | {v}"


print(f"# Full robot method: episodes {lo}-{hi - 1} (scripts/stage2/analyze_full.py; plan: docs/handoff/07_FULL_ROBOT_PLAN.md)\n")
print("| model | method | episodes finished (run 1 / 2) | success % | run 1 / 2 | progress % | out of budget % | stopped early, not done % | crashes |")
print("|---|---|---|---|---|---|---|---|---|")
for m in MODELS:
    for k in METHODS:
        r = D[m][k]
        one = [100 * np.mean([succ(x.get(i, {})) for i in range(lo, hi)]) for x in r]
        print(f"| {m} | {k} | {len(r[0])} / {len(r[1])} | {100 * arr(m, k, succ).mean():.1f} | {one[0]:.1f} / {one[1]:.1f} | "
              f"{100 * arr(m, k, prog).mean():.1f} | {100 * arr(m, k, capf).mean():.1f} | {100 * arr(m, k, early).mean():.1f} | "
              f"{int(sum(e.get('crash', 0) for x in r for e in x.values()))} |")
print("\n| who | comparison | success difference (points) [95% range] | verdict |\n|---|---|---|---|")
for who, ms in (("both models", MODELS), *((m, [m]) for m in MODELS)):
    for b in ("plain", "advice", "evu"):
        print(f"| {who} | full minus {b} | {diff(ms, 'full', b)} |")
    print(f"| {who} | advice minus plain | {diff(ms, 'advice', 'plain')} |")
    print(f"| {who} | evu minus plain | {diff(ms, 'evu', 'plain')} |")
print("\nTask progress, both models: full minus plain", diff(MODELS, "full", "plain", prog).replace(" |", ","))
