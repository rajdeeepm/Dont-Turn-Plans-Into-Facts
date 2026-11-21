"""Move every PARTNR-Dialog chunk that started before the LLawCo fixes (logs/llawco_fix_time; patch_llawco.py
patch_reset + patch_bookkeeping) out of the results tree, all conditions, so the driver re-runs it (cache miss).
Before the fixes, (a) the `ours` ledger leaked across the episodes of a chunk and (b) LLawCo's own graph
bookkeeping aborted some episodes in every condition. Crashed episodes cannot be patched by re-running just
them: vLLM greedy decoding is not batch-invariant, so a re-run is a new draw (verify_crash_reruns.py). The
moved chunks are kept under stage2/results_dialog_v1/pre_fix/<model>/<cond>/ for the appendix.

    python3 repo/scripts/stage2/quarantine_prefix.py qwen35_4b ...
"""

from __future__ import annotations

import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path("/mnt/brain5/scratch/rajdeepm/cse595_project")
TS = re.compile(rb"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),")


def started(log: Path) -> float | None:
    with open(log, "rb") as f:
        m = TS.search(f.read(200_000))
    return datetime.strptime(m.group(1).decode(), "%Y-%m-%d %H:%M:%S").timestamp() if m else None


def main() -> None:
    fix = float((ROOT / "logs/llawco_fix_time").read_text())
    for m in sys.argv[1:]:
        for cond in ("raw", "prompt", "ours"):
            src = ROOT / "stage2/results_dialog" / m / cond
            moved = kept = 0
            for chunk in sorted(p for p in src.glob("*") if p.is_dir()):
                log = chunk / "run.log"
                t = started(log) if log.exists() else None
                if t is not None and t >= fix:
                    kept += 1
                    continue
                dst = ROOT / "stage2/results_dialog_v1/pre_fix" / m / cond / chunk.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                if dst.exists():
                    shutil.rmtree(dst)
                shutil.move(str(chunk), str(dst))
                moved += 1
            print(f"{m}/{cond}: moved {moved} pre-fix chunks, kept {kept} started after the fix")
        res = ROOT / "stage2/results_dialog" / m / "results.jsonl"
        if res.exists():
            shutil.move(str(res), str(ROOT / "stage2/results_dialog_v1/pre_fix" / m / "results.jsonl"))


if __name__ == "__main__":
    main()
