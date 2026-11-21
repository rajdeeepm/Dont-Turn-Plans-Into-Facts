"""Stage 2 on PARTNR-Dialog (restored; see restore_partnr_dialog.py): RoCo communicative planners,
task giver + task receiver, under three dialogue conditions (resumable).

  raw     LLawCo's stock dialogue rendering ("Step k, task giver: ...")
  prompt  stock rendering + one fixed reminder that messages may be plans, not facts
  ours    speech-act tags + ledger of partner plans / requests / unverified reports

Everything else is identical: model, decoding (greedy, seed 0, thinking off; patch_llawco.py),
episodes. One process per (condition, chunk of episodes); rendering is pinned to OUR GPUs.

    python3 scripts/stage2/run_partnr_dialog.py --model google/gemma-4-12B-it --short gemma4_12b \
        --port 8030 --gpus 5 --workers 12 --split val_mini --n 100
    python3 scripts/stage2/run_partnr_dialog.py --short gemma4_12b --summary
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import signal
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(os.environ.get("ROOT", f"/mnt/brain5/scratch/{os.environ.get('USER', 'rajdeepm')}/cse595_project"))
LLAWCO = ROOT / "stage2/llawco/LLawCo_partnr"
CRASHFIX = ROOT / "stage2/results_dialog_crashfix"
MM = ROOT / "stage2/bin/micromamba"
SYS_GL = "/lib/x86_64-linux-gnu"
EP = re.compile(r"Metrics For Run 0 Episode (\d+):")
SKIP = re.compile(r"Skipping evaluating episode: (\d+)")
MET = re.compile(r"(task_percent_complete|task_state_success): ([0-9.]+)")


def n_episodes(split: str) -> int:
    with gzip.open(LLAWCO / f"data/datasets/partnr_episodes/v0_0/{split}.json.gz", "rt") as f:
        return len(json.load(f)["episodes"])


def parse_log(text: str) -> dict[int, dict]:
    """Per-episode metrics from a planner_demo log (the run prints a block per episode)."""
    out, cur = {}, None
    for line in text.splitlines():
        line = re.sub(r"\x1b\[[0-9;]*m", "", line)
        m = SKIP.search(line)
        if m:  # the planner crashed on the model's own output (bad node name, ...): a failed episode
            out[int(m.group(1))] = {"task_state_success": 0.0, "crashed": True}
            cur = None
            continue
        m = EP.search(line)
        if m:
            cur = int(m.group(1))
            out[cur] = {}
            continue
        if line.startswith("Metrics For Run 0:") or line.startswith("Metrics Across"):
            cur = None
        m = MET.search(line)
        if m and cur is not None:
            out[cur][m.group(1)] = float(m.group(2))
    return out


def run_chunk(args, cond: str, sid: int, eid: int, gpu: str) -> dict:
    out = Path(args.out) / args.short / cond / f"{sid:04d}-{eid:04d}"
    log = out / "run.log"
    if log.exists() and "Metrics Across All Runs" in log.read_text(errors="replace"):
        return {"cond": cond, "chunk": (sid, eid), "cached": True}
    if args.skip_started and log.exists():  # another driver (second server replica) owns this chunk
        return {"cond": cond, "chunk": (sid, eid), "skipped": "started elsewhere"}
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, MAMBA_ROOT_PREFIX=str(ROOT / "stage2/mamba"), OMP_NUM_THREADS="6", MKL_NUM_THREADS="6",
               LD_PRELOAD=":".join(f"{SYS_GL}/{l}" for l in
                                   ("libGLdispatch.so.0", "libEGL.so.1", "libOpenGL.so.0", "libGL.so.1")),
               __EGL_VENDOR_LIBRARY_FILENAMES="/usr/share/glvnd/egl_vendor.d/10_nvidia.json",
               OPENAI_BASE_URL=f"http://127.0.0.1:{args.port}/v1", OPENAI_API_KEY="EMPTY", OPENAI_ENDPOINT="dummy",
               P2F_MODEL=args.model, P2F_BASE_URL=f"http://127.0.0.1:{args.port}/v1",
               P2F_SPEECH_ACTS={"raw": "0", "prompt": "prompt", "ours": "1"}[cond])
    if args.no_template_kwargs:  # e.g. Mistral: its chat template rejects chat_template_kwargs
        env["P2F_NO_TEMPLATE_KWARGS"] = "1"
    cmd = [str(MM), "run", "-n", "habitat-llm", "python", "-m", "habitat_llm.examples.planner_demo",
           "--config-name", "baselines/roco_comm.yaml",
           f"habitat.dataset.data_path=data/datasets/partnr_episodes/v0_0/{args.split}.json.gz",
           "llm@evaluation.agents.agent_0.planner.plan_config.llm=openai_chat",
           "llm@evaluation.agents.agent_1.planner.plan_config.llm=openai_chat",
           "evaluation.agents.agent_0.planner.plan_config.constrained_generation=False",
           "evaluation.agents.agent_1.planner.plan_config.constrained_generation=False",
           f"habitat.simulator.habitat_sim_v0.gpu_device_id={gpu}",
           # habitat's defaults shuffle episodes, group them by scene and switch scenes after 10k sim steps, so
           # start_id/end_id would select a step-count-dependent (hence condition-dependent) set of episodes
           "habitat.environment.iterator_options.shuffle=False",
           "habitat.environment.iterator_options.group_by_scene=False",
           "habitat.environment.iterator_options.max_scene_repeat_steps=-1",
           f"hydra.run.dir={out}", f"evaluation.start_id={sid}", f"evaluation.end_id={eid}"]
    with open(log, "w") as f:
        # own process group: on timeout kill micromamba AND the python it spawned (killing only the
        # wrapper left the planner running as an orphan)
        p = subprocess.Popen(cmd, cwd=LLAWCO, env=env, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            rc = p.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            rc = "timeout"
    return {"cond": cond, "chunk": (sid, eid), "rc": rc, "episodes": len(parse_log(log.read_text(errors="replace")))}


def summarize(args) -> None:
    rows, errors = {}, {}
    # main run first, then single-episode reruns of crashed episodes (--episodes ... --out CRASHFIX), which
    # replace the crashed row: with greedy decoding an episode that did not crash is unaffected by the
    # bookkeeping fix (patch_llawco.patch_bookkeeping changes only code paths that used to raise)
    for root, rerun in ((Path(args.out, args.short), False), (Path(CRASHFIX, args.short), True)):
        for log in sorted(root.glob("*/*/run.log")):
            cond = log.parts[-3]
            text = log.read_text(errors="replace")
            # episodes that crashed print this and are skipped: report per condition,
            # since a condition-dependent crash rate would bias the comparison
            errors[cond] = errors.get(cond, 0) + text.count("An error occurred while running the episode")
            for ep, m in parse_log(text).items():
                if not rerun and (cond, ep) in rows:  # each episode must run once per condition (fixed order)
                    print(f"WARNING {cond}: episode {ep} appears in more than one chunk log")
                if rerun and (cond, ep) not in rows:
                    continue  # only replaces an episode of the main run
                if rerun and not rows[(cond, ep)]["crashed"]:
                    continue
                rows[(cond, ep)] = {"cond": cond, "episode": ep, "success": m.get("task_state_success"),
                                    "progress": m.get("task_percent_complete"), "crashed": bool(m.get("crashed")),
                                    "rerun_after_crash": rerun}
    rows = list(rows.values())
    Path(args.out, args.short, "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    by = {}
    for r in rows:
        by.setdefault(r["cond"], []).append(r)
    print("crashed episodes rerun after the bookkeeping fix:",
          {c: sum(r["rerun_after_crash"] for r in rs) for c, rs in by.items()})
    for cond, rs in sorted(by.items()):
        s = [r["success"] for r in rs if r["success"] is not None]
        p = [r["progress"] for r in rs if r["progress"] is not None]
        crashed = sum(r["crashed"] for r in rs)
        print(f"{args.short} {cond}: n={len(rs)} success={sum(s) / max(1, len(s)):.3f} (crashed episodes count as "
              f"failures; {crashed} crashed) progress={sum(p) / max(1, len(p)):.3f} (completed episodes)")
    print("episode errors by condition:", errors)
    common = set.intersection(*[{r["episode"] for r in rs} for rs in by.values()]) if by else set()
    print(f"episodes finished under every condition: {len(common)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="")
    ap.add_argument("--short", required=True)
    ap.add_argument("--port", type=int, default=8030)
    ap.add_argument("--conditions", default="raw,prompt,ours")
    ap.add_argument("--split", default="val_mini")
    ap.add_argument("--n", type=int, default=0, help="first N episodes (0 = all)")
    ap.add_argument("--chunk", type=int, default=5, help="episodes per process (scene loading is amortized)")
    ap.add_argument("--gpus", default="5")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--timeout", type=int, default=4 * 3600)
    ap.add_argument("--out", default=str(ROOT / "stage2/results_dialog"))
    ap.add_argument("--summary", action="store_true")
    # a second driver on a second server replica: take chunks from the end, starting at --from-episode
    ap.add_argument("--from-episode", type=int, default=0)
    ap.add_argument("--reverse", action="store_true")
    ap.add_argument("--skip-started", action="store_true", help="leave chunks whose log already exists")
    ap.add_argument("--no-template-kwargs", action="store_true", help="do not send chat_template_kwargs")
    ap.add_argument("--episodes", default="", help="comma-separated episode ids, one process each")
    args = ap.parse_args()
    if args.summary:
        return summarize(args)
    total = n_episodes(args.split)
    n = min(args.n or total, total)
    chunks = [(s, min(s + args.chunk, n)) for s in range(0, n, args.chunk) if s >= args.from_episode]
    if args.episodes:  # single episodes (reruns of crashed ones)
        chunks = [(e, e + 1) for e in sorted({int(x) for x in args.episodes.split(",")})]
    if args.reverse:
        chunks = chunks[::-1]
    gpus = args.gpus.split(",")
    jobs = [(c, s, e) for s, e in chunks for c in args.conditions.split(",")]  # interleaved: paired early
    print(f"{len(jobs)} jobs: {n} of {total} {args.split} episodes x {args.conditions}, chunks of {args.chunk}, "
          f"GPUs {gpus}, {args.workers} workers", flush=True)
    with ThreadPoolExecutor(args.workers) as ex:
        futs = [ex.submit(run_chunk, args, c, s, e, gpus[i % len(gpus)]) for i, (c, s, e) in enumerate(jobs)]
        for i, fut in enumerate(as_completed(futs), 1):
            print(f"[{i}/{len(jobs)}] {fut.result()}", flush=True)
    summarize(args)


if __name__ == "__main__":
    sys.exit(main())
