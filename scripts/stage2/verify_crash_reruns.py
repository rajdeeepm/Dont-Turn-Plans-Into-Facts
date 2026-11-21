"""Replay check (result: FAILS -- 0/6 re-runs replay their original past the first 1-5 actions, because vLLM greedy
decoding is not batch-invariant; hence the full re-run in fix_rerun_partnr_dialog.sh). The premise tested: the
re-run must replay the original episode action-for-action up to the point where the original crashed (the fix
changes nothing before that point). Prints, per re-run episode, how much of the original action sequence the
re-run reproduces exactly. Runs on the DL box.

    python3 repo/scripts/stage2/verify_crash_reruns.py   > crash_rerun_check.json
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path("/mnt/brain5/scratch/rajdeepm/cse595_project/stage2")
ANSI = re.compile(r"\x1b\[[0-9;]*m")
EXEC = re.compile(r"Now Executing: (.*)$")


def actions(log: Path, ep: int) -> list[str]:
    out, on = [], False
    for line in ANSI.sub("", log.read_text(errors="replace")).splitlines():
        s = line.strip()
        if s == f"Episode {ep}":
            on, out = True, []
            continue
        if on and (s.startswith(f"Skipping evaluating episode: {ep}") or s.startswith(f"Metrics For Run 0 Episode {ep}:")):
            break
        if on and re.fullmatch(r"Episode \d+", s):
            break
        m = EXEC.search(line)
        if on and m:
            out.append(m.group(1))
    return out


def main() -> None:
    res = []
    for new in sorted((ROOT / "results_dialog_v1/crashfix_attempt_nondeterministic").glob("*/*/*/run.log")):
        m, cond, chunk = new.parts[-4], new.parts[-3], new.parts[-2]
        ep = int(chunk.split("-")[0])
        old = next((p / "run.log" for p in (ROOT / "results_dialog_v1/pre_fix" / m / cond).glob("*")
                    if p.is_dir() and int(p.name.split("-")[0]) <= ep < int(p.name.split("-")[1])), None)
        if old is None or not old.exists():
            continue
        a, b = actions(old, ep), actions(new, ep)
        k = 0
        while k < min(len(a), len(b)) and a[k] == b[k]:
            k += 1
        res.append({"model": m, "cond": cond, "episode": ep, "old_actions": len(a), "new_actions": len(b),
                    "identical_prefix": k, "replays_to_crash": k >= len(a) - 1})
    print(json.dumps(res, indent=1))
    ok = sum(r["replays_to_crash"] for r in res)
    print(f"# {ok}/{len(res)} re-runs replay the original episode up to its crash point")


if __name__ == "__main__":
    main()
