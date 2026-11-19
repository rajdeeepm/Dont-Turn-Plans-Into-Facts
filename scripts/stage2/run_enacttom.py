"""Embodied validation on EnactToM: run each task under each dialogue condition (resumable).

One process per (condition, task); each process renders on one of OUR GPUs (--gpus), never on
GPUs we were not given (EnactToM's own parallel runner uses every GPU nvidia-smi lists).
Conditions differ only in how received messages reach the planner:
  raw   stock EnactToM text ("Agent_k said: ...")
  prompt  stock text + one fixed reminder that messages may be plans, not facts (prompt-only control)
  ours  speech-act tags + ledger of teammate plans not yet done / requests / unverified reports
Decoding is identical across conditions (greedy, seed 0, thinking off; see patch_enacttom.py).

    python3 scripts/stage2/run_enacttom.py --model google/gemma-4-12B-it --port 8011 \
        --short gemma4_12b --conditions raw,ours --gpus 7 --workers 8
Results: <out>/<short>/<cond>/<split>/<task_id>/results/benchmark_summary.json; summarise with --summary.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(os.environ.get("ROOT", f"/mnt/brain5/scratch/{os.environ.get('USER', 'rajdeepm')}/cse595_project"))
ENACT = ROOT / "stage2b/EnactTom"
DATA = ENACT / "data/enact_tom_300_public"
MM = ROOT / "stage2/bin/micromamba"
SYS_GL = "/lib/x86_64-linux-gnu"


def paper_subset(splits: list[str], subset: str = "paper") -> list[tuple[str, Path]]:
    """subset="paper": the 40+40 tasks EnactToM's paper evaluates (manifest.json); "all": all 150+150.
    Paper-subset tasks come first, so a partial "all" run still contains the paper subset."""
    man = json.loads((DATA / "manifest.json").read_text())["paper_evaluation_subsets"]
    first, rest = [], []
    for sp in splits:
        ids = set(man[sp]["task_ids"])
        for f in sorted((DATA / sp).glob("*.json")):
            (first if json.loads(f.read_text())["task_id"] in ids else rest).append((sp, f))
    return first + (rest if subset == "all" else [])


def run_one(args, cond: str, split: str, task: Path, gpu: str) -> dict:
    tid = json.loads(task.read_text())["task_id"]
    out = Path(args.out) / args.short / cond / split / tid
    summ = out / "results/benchmark_summary.json"  # EnactToM writes under <output-dir>/results
    if summ.exists():
        return {"cond": cond, "task": tid, "cached": True}
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ,
               MAMBA_ROOT_PREFIX=str(ROOT / "stage2/mamba"), OMP_NUM_THREADS="6", MKL_NUM_THREADS="6",
               CUDA_VISIBLE_DEVICES=gpu,
               # conda's own libglvnd breaks NVIDIA EGL on these hosts; use the system dispatch libs
               LD_PRELOAD=":".join(f"{SYS_GL}/{l}" for l in
                                   ("libGLdispatch.so.0", "libEGL.so.1", "libOpenGL.so.0", "libGL.so.1")),
               __EGL_VENDOR_LIBRARY_FILENAMES="/usr/share/glvnd/egl_vendor.d/10_nvidia.json",
               OPENAI_BASE_URL=f"http://127.0.0.1:{args.port}/v1", OPENAI_API_KEY="EMPTY",
               P2F_DECODING="1", P2F_THINKING="1" if args.thinking else "0",
               P2F_SPEECH_ACTS=cond, P2F_SRC=str(ROOT / "repo/src"), P2F_CHATTY="1" if args.chatty else "0",
               P2F_BASE_URL=f"http://127.0.0.1:{args.port}/v1", P2F_MODEL=args.model)
    cmd = [str(MM), "run", "-n", "enacttom-habitat", "./enacttom/run.sh", "benchmark", "--task", str(task),
           "--llm", "openai_chat", "--model", args.model, "--num-times", "1", "--output-dir", str(out)]
    with open(out / "run.log", "w") as log:
        try:
            rc = subprocess.run(cmd, cwd=ENACT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                timeout=args.timeout).returncode
        except subprocess.TimeoutExpired:
            rc = "timeout"
    return {"cond": cond, "task": tid, "rc": rc, "ok": summ.exists()}


def summarize(args) -> None:
    rows = []
    for f in Path(args.out, args.short).glob("*/*/*/results/benchmark_summary.json"):
        cond, split, tid = f.parts[-5], f.parts[-4], f.parts[-3]
        for r in json.loads(f.read_text()).get("results", []):
            ev = r.get("evaluation") or {}
            rows.append({"cond": cond, "split": split, "task": tid, "category": r.get("category"),
                         "success": bool(r.get("success")), "progress": ev.get("percent_complete"),
                         "turns": r.get("turns"), "error": r.get("error")})
    Path(args.out, args.short, "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    by = {}
    for r in rows:
        by.setdefault(r["cond"], []).append(r)
    for cond, rs in sorted(by.items()):
        prog = [r["progress"] for r in rs if isinstance(r["progress"], (int, float))]
        print(f"{args.short} {cond}: n={len(rs)} success={sum(r['success'] for r in rs) / len(rs):.3f} "
              f"progress={sum(prog) / max(1, len(prog)):.3f}")
    common = set.intersection(*[{r["task"] + r["split"] for r in rs} for rs in by.values()]) if by else set()
    print(f"tasks finished under every condition: {len(common)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="served model name")
    ap.add_argument("--short", required=True)
    ap.add_argument("--port", type=int, default=8011)
    ap.add_argument("--conditions", default="raw,prompt,ours")
    ap.add_argument("--splits", default="standard,hard")
    ap.add_argument("--gpus", default="7", help="comma list of GPUs to render on (ours only)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0, help="first N tasks per split (0 = all)")
    ap.add_argument("--subset", choices=["paper", "all"], default="paper")
    ap.add_argument("--thinking", action="store_true")
    ap.add_argument("--chatty", action="store_true", help="plan-announcing teammates (patch 4), all conditions")
    ap.add_argument("--timeout", type=int, default=5400)
    ap.add_argument("--out", default=str(ROOT / "stage2b/results"))
    ap.add_argument("--summary", action="store_true")
    args = ap.parse_args()
    if args.thinking:
        args.short += "-think"
    if args.chatty:
        args.short += "-chatty"
    if args.summary:
        return summarize(args)
    tasks = paper_subset(args.splits.split(","), args.subset)
    if args.limit:
        tasks = [t for sp in args.splits.split(",") for t in [x for x in tasks if x[0] == sp][:args.limit]]
    gpus = args.gpus.split(",")
    # interleave conditions so a partial run still gives paired results
    jobs = [(c, sp, f) for sp, f in tasks for c in args.conditions.split(",")]
    print(f"{len(jobs)} jobs ({len(tasks)} tasks x {args.conditions}) on GPUs {gpus}, {args.workers} workers",
          flush=True)
    lock, done = threading.Lock(), [0]
    with ThreadPoolExecutor(args.workers) as ex:
        futs = [ex.submit(run_one, args, c, sp, f, gpus[i % len(gpus)]) for i, (c, sp, f) in enumerate(jobs)]
        for fut in as_completed(futs):
            r = fut.result()
            with lock:
                done[0] += 1
                print(f"[{done[0]}/{len(jobs)}] {r}", flush=True)
    summarize(args)


if __name__ == "__main__":
    sys.exit(main())
