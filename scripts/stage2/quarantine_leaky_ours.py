"""Move PARTNR-Dialog `ours` chunks that started before the per-episode ledger reset (patch_llawco.patch_reset)
out of the results tree. Before the fix, the speech-act ledger lived on the planner object, which LLawCo keeps
for a whole chunk of episodes, so episodes 2..5 of a chunk saw the previous episodes' partner plans, requests
and reports. raw / prompt do not use the ledger and are unaffected. The moved chunks are kept under
stage2/results_dialog_leaky_v1 (for the appendix), and the driver then re-runs them (cache miss).

    python3 repo/scripts/stage2/quarantine_leaky_ours.py qwen35_4b ...   (fix time from logs/llawco_fix_time)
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
        for base in ("results_dialog", "results_dialog_b", "results_dialog_c"):
            src = ROOT / "stage2" / base / m / "ours"
            moved = kept = 0
            for chunk in sorted(p for p in src.glob("*") if p.is_dir()):
                log = chunk / "run.log"
                t = started(log) if log.exists() else None
                if t is not None and t >= fix:
                    kept += 1
                    continue
                dst = ROOT / "stage2/results_dialog_leaky_v1" / base / m / "ours" / chunk.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                if dst.exists():
                    shutil.rmtree(dst)
                shutil.move(str(chunk), str(dst))
                moved += 1
            if moved or kept:
                print(f"{base}/{m}/ours: quarantined {moved}, kept {kept} (started after the fix)")


if __name__ == "__main__":
    main()
