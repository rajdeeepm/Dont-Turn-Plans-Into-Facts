"""Loop audit (review 09, step 1): per run, the longest streak of one identical high-level action by either robot,
and what kind of loop it is.

    python3 loop_kinds.py <pilot dir>/<model> <arms, comma-separated>

Kinds (streaks of 10+): wait (Wait); talk (Talk); failing action (fewer than half of the streak's results are
'Successful'); repeat of a successful action (e.g. Navigate to the same place again and again). Shorter streaks:
'no loop'. Prints, per arm, failed runs by kind and how many successful runs also had a 10+ streak.
"""
import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from episode_log import ANSI, episodes, facts  # noqa: E402

ACT = re.compile(r"Now Executing: \{(\d+): \((.*)\)\}")


def kind_of(lines: list) -> tuple:
    seq = {"0": [], "1": []}
    for i, line in enumerate(lines):
        m = ACT.search(line)
        if m:
            res = next((x for x in lines[i + 1:i + 60] if x.startswith("Result:") or "Now Executing" in x), "")
            seq[m[1]].append((m[2], res if res.startswith("Result:") else ""))
    best = (0, "", [])
    for s in seq.values():
        k = 0
        for j in range(len(s)):
            k = k + 1 if j and s[j][0] == s[j - 1][0] else 1
            if k > best[0]:
                best = (k, s[j][0], [r for _, r in s[j - k + 1:j + 1]])
    n, act, res = best
    if n < 10:
        return n, "no loop"
    if act.startswith("'Wait"):
        return n, "wait"
    if act.startswith("'Talk"):
        return n, "talk"
    if sum("Successful" in r for r in res) < len(res) / 2:
        return n, "failing action"
    return n, "repeat of a successful action"


def main() -> None:
    root, arms = Path(sys.argv[1]), sys.argv[2].split(",")
    for arm in arms:
        c = collections.Counter()
        for f in sorted((root / arm).glob("*/run.log")):
            for e in episodes(ANSI.sub("", f.read_text(errors="replace"))):
                ok = facts(e).get("task_state_success") == 1.0
                c[("success" if ok else "fail", kind_of(e["lines"])[1])] += 1
        fails = {k: v for (s, k), v in c.items() if s == "fail"}
        looped_ok = sum(v for (s, k), v in c.items() if s == "success" and k != "no loop")
        print(f"{arm}: failed {sum(fails.values())} -> " + ", ".join(f"{k} {v}" for k, v in sorted(fails.items()))
              + f" | successful runs with a 10+ streak: {looped_ok}")


if __name__ == "__main__":
    main()
