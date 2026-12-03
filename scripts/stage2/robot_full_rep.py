"""Second worker for robot_full.sh: same model, code and settings on another GPU, taking chunks from the end.

    python3 robot_full_rep.py <gpu> <port> <short> <hf model>      (server already up on <port>)
Each chunk runs in <set>_rep/ and is renamed into <set>/ once finished, only if the first worker has not started it
(that worker then skips it as done). If both ran a chunk, the first worker's copy is kept. Success is never read here.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_partnr_dialog as d  # noqa: E402

gpu, port, short, hf = sys.argv[1:5]
CONDS = "raw,raw2,full,full2,advice,advice2,evu,evu2".split(",")


def job(s, cond, sid):
    main = d.ROOT / "stage2" / s / short / cond / f"{sid:04d}-{sid + 5:04d}"
    if main.exists():
        return f"{s} {cond} {sid}: first worker has it"
    rep = d.ROOT / "stage2" / f"{s}_rep" / short / cond / main.name
    a = SimpleNamespace(model=hf, short=short, port=int(port), split="val_mini", timeout=4 * 3600,
                        out=str(d.ROOT / "stage2" / f"{s}_rep"), skip_started=False, no_template_kwargs=False)
    r = d.run_chunk(a, cond, sid, sid + 5, gpu)
    log = rep / "run.log"
    if r.get("rc", 0) == 0 and "Metrics Across All Runs" in log.read_text(errors="replace"):
        main.parent.mkdir(parents=True, exist_ok=True)
        try:
            if not main.exists():
                os.rename(rep, main)
                return f"{s} {cond} {sid}: moved in"
        except OSError:
            pass
        return f"{s} {cond} {sid}: first worker started it, kept theirs"
    return f"{s} {cond} {sid}: not finished {r}"


def safe(j):
    try:
        print(job(*j), flush=True)
    except Exception as e:  # noqa: BLE001  one bad chunk must not stop the rest
        print(j, "ERROR", repr(e), flush=True)


jobs = [(s, c, sid) for s, lo, hi in (("results_full", 250, 350), ("results_full_first150", 0, 150))
        for sid in range(hi - 5, lo - 1, -5) for c in CONDS]
with ThreadPoolExecutor(12) as ex:
    list(ex.map(safe, jobs))
print("REP DONE", short, flush=True)
