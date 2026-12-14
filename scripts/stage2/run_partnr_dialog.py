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

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from p2f.partnr.partner import TRACK_B_PATCHES, Settings, run_settings

ROOT = Path(os.environ.get("ROOT", f"/mnt/brain5/scratch/{os.environ.get('USER', 'rajdeepm')}/cse595_project"))
# P2F_LLAWCO selects another checkout (roadmap Stage 0: stage2/llawco/LLawCo_s0, patched with patch_llawco.py --s0)
LLAWCO = Path(os.environ.get("P2F_LLAWCO", str(ROOT / "stage2/llawco/LLawCo_partnr")))
MM = ROOT / "stage2/bin/micromamba"
# system GL libraries preloaded for habitat-sim; P2F_SYS_GL overrides it on hosts missing some of them (dl21 lacks
# libOpenGL.so.0: stage2/gl_dl21/lib holds Ubuntu's libopengl0 matching its installed libglvnd)
SYS_GL = os.environ.get("P2F_SYS_GL", "/lib/x86_64-linux-gnu")
EP = re.compile(r"Metrics For Run 0 Episode (\d+):")
SKIP = re.compile(r"Skipping evaluating episode: (\d+)")
PARTNER_SKIP = re.compile(r"\[p2f\] scripted skip uid=[01] ep=(\d+) reason=")
MET = re.compile(r"(task_percent_complete|task_state_success): ([0-9.]+)")


def n_episodes(split: str) -> int:
    with gzip.open(LLAWCO / f"data/datasets/partnr_episodes/v0_0/{split}.json.gz", "rt") as f:
        return len(json.load(f)["episodes"])


def parse_log(text: str) -> dict[int, dict]:
    """Per-episode metrics from a planner_demo log (the run prints a block per episode)."""
    out, cur, partner_skips = {}, None, set()
    for line in text.splitlines():
        line = re.sub(r"\x1b\[[0-9;]*m", "", line)
        if m := PARTNER_SKIP.search(line):
            partner_skips.add(int(m[1]))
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
    for ep in partner_skips & out.keys():
        out[ep]["partner_skipped"] = True
    return out


def flags(cond: str) -> tuple[str, set]:
    """'full2_t_o' -> ('full2', {'_t', '_o'}): _t talk hook on, _o oracle true-state block (Stage 2 diagnostic);
    Stage 4 (review 09): _m oracle rows with locations withheld, _n no approach hint ('state3_o_m_n')."""
    base, fl = cond, set()
    while base[-2:] in ("_t", "_o", "_m", "_n"):
        fl.add(base[-2:])
        base = base[:-2]
    return base, fl


def check_arm(cond: str) -> None:
    """_m and _n only make sense on a true-state arm (state*_o...): refuse anything else (review 10)."""
    base, fl = flags(cond)
    if fl & {"_m", "_n"} and not (base.startswith("state") and "_o" in fl):
        sys.exit(f"arm {cond}: _m/_n are only for state*_o arms")


def episode_ids(split: str) -> list[str]:
    """episode_id at each position of the dataset file (start_id/end_id are positions, not ids)."""
    with gzip.open(LLAWCO / f"data/datasets/partnr_episodes/v0_0/{split}.json.gz", "rt") as f:
        return [str(e["episode_id"]) for e in json.load(f)["episodes"]]


def track_b_files():
    """Refuse partial or old Track B installs before writing a manifest or launching a job."""
    files = []
    missing = []
    for path, markers in TRACK_B_PATCHES.items():
        relative = f"habitat_llm/{path}"
        file = LLAWCO / relative
        source = file.read_text(errors="replace") if file.is_file() else ""
        missing.extend(f"{relative} ({marker})" for marker in markers if f"# >>> p2f patch: {marker}" not in source)
        files.append(relative)
    if missing:
        raise ValueError(f"Track B requires the current patches s0j2/s0k2/s0l3 in {LLAWCO}. Missing {', '.join(missing)}. "
                         "Apply scripts/stage2/patch_llawco.py --s0 to a fresh copy of the s9 checkout.")
    return files


def manifest(args) -> dict:
    """What this run used (roadmap Stage 0: pinning). Written once per <out>/<short>; a later driver with different
    pins refuses to add to the same directory, so results from different code or data are never mixed."""
    import hashlib
    import urllib.request

    partner_settings = run_settings()
    partner_files = track_b_files() if partner_settings else []

    def sha(p):
        return hashlib.sha256(Path(p).read_bytes()).hexdigest() if Path(p).exists() else None

    def git(*a, cwd=ROOT / "repo"):
        try:
            return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, timeout=30).stdout.strip()
        except Exception:  # noqa: BLE001
            return None
    try:
        models = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{args.port}/v1/models", timeout=30).read())
        version = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{args.port}/version", timeout=30).read())
    except Exception as e:  # noqa: BLE001
        models, version = {"error": repr(e)}, None
    hf = Path(os.environ.get("HF_HOME", str(ROOT / "hf"))) / "hub" / ("models--" + args.model.replace("/", "--")) / "refs/main"
    planner = (LLAWCO / "habitat_llm/planner/roco_planner_comm.py").read_text(errors="replace")
    baked = sorted(set(re.findall(r"_sys.path.insert\(0, '([^']+)'\)", planner)))  # the p2f code the planner imports
    patched = ["habitat_llm/planner/roco_planner_comm.py", "habitat_llm/llm/openai_chat.py",
               "habitat_llm/world_model/dynamic_world_graph.py", "habitat_llm/world_model/world_graph.py",
               "habitat_llm/agent/env/environment_interface.py"]  # speech queue + stale-event serial (patch_s0f)
    p2f_src = os.environ.get("PYTHONPATH", "")
    p2f_files = ["full_belief.py", "commitments.py", "adapter.py"]
    if partner_settings:
        patched.extend(path for path in partner_files if path not in patched)
        p2f_files.append("partner.py")
    return {"llawco": str(LLAWCO), "llawco_commit": git("rev-parse", "HEAD", cwd=LLAWCO),
            "llawco_patched_sha256": {f: sha(LLAWCO / f) for f in patched},
            "dataset": args.split, "dataset_sha256": sha(LLAWCO / f"data/datasets/partnr_episodes/v0_0/{args.split}.json.gz"),
            "p2f_pythonpath": p2f_src, "p2f_imported_from": baked,
            "p2f_files_sha256": {f"{d}/{f}": sha(Path(d) / "p2f/partnr" / f) for d in baked
                                 for f in p2f_files},
            "model_revision": hf.read_text().strip() if hf.exists() else None,
            "served_model_root": [m.get("root") for m in models.get("data", [])] if "data" in models else None,
            "packages_sha256": hashlib.sha256(subprocess.run([str(MM), "run", "-r", str(ROOT / "stage2/mamba"), "-n", "habitat-llm",
                                                             "pip", "freeze"], capture_output=True, text=True).stdout.encode()
                                              ).hexdigest() if MM.exists() else None,
            "repo_commit": next((Path(d).parent.joinpath("COMMIT_BASE").read_text().strip() for d in baked
                                 if Path(d).parent.joinpath("COMMIT_BASE").exists()), git("rev-parse", "HEAD")),
            "model": args.model, "served_models": [m.get("id") for m in models.get("data", [])] if "data" in models else models,
            "vllm_version": version, "decoding": {"thinking": os.environ.get("P2F_THINKING", "0"), "max_tokens": os.environ.get("P2F_MAX_TOKENS", "250"),
                                                  "parse_max_tokens": os.environ.get("P2F_PARSE_MAX_TOKENS", "512"), "top_k": os.environ.get("P2F_TOP_K", ""),
                                                  "presence_penalty": os.environ.get("P2F_PRESENCE_PENALTY", ""),
                                                  **({"sampling": "1", "temperature": os.environ.get("P2F_TEMPERATURE", ""),
                                                      "top_p": os.environ.get("P2F_TOP_P", "")}
                                                     if os.environ.get("P2F_SAMPLING") == "1" else {}),  # only then (review 11)
                                                  "seed": os.environ.get("P2F_SEED", "0"), "chat_template_kwargs": not args.no_template_kwargs},
            "only_agent": os.environ.get("P2F_ONLY_AGENT", ""),
            **({"partner_settings": partner_settings} if partner_settings else {})}


PINNED = ("llawco", "llawco_patched_sha256", "dataset", "dataset_sha256", "p2f_imported_from", "p2f_files_sha256", "model",
          "model_revision", "served_model_root", "vllm_version", "packages_sha256", "decoding", "only_agent", "partner_settings",
          "pairing")


def check_ids(text: str, want: set) -> dict:
    """Exactly the expected episodes, each once, each with a metrics block (or an explicit crash)."""
    eps = re.findall(r"Metrics For Run 0 Episode (\d+):", re.sub(r"\x1b\[[0-9;]*m", "", text))
    parsed = parse_log(text)
    empty = sorted(i for i, m in parsed.items() if not m.get("crashed") and "task_state_success" not in m)
    got = set(map(str, parsed))
    dup = sorted({e for e in eps if eps.count(e) > 1})
    return {"ids_ok": got == want and not dup and not empty, "missing": sorted(want - got), "extra": sorted(got - want),
            "duplicate": dup, "no_metrics": empty}


def run_chunk(args, cond: str, sid: int, eid: int, gpu: str) -> dict:
    out = Path(args.out) / args.short / cond / f"{sid:04d}-{eid:04d}"
    log = out / "run.log"
    want = set(episode_ids(args.split)[sid:eid])
    if log.exists() and "Metrics Across All Runs" in log.read_text(errors="replace"):
        chk = check_ids(log.read_text(errors="replace"), want)
        if not chk["ids_ok"]:  # a cached log for other episodes (other split or file): never reuse it
            print(f"ERROR cached {cond} {sid}-{eid}: {chk}", flush=True)
        return {"cond": cond, "chunk": (sid, eid), "cached": True, **chk}
    if args.skip_started and log.exists():  # another driver (second server replica) owns this chunk
        return {"cond": cond, "chunk": (sid, eid), "skipped": "started elsewhere"}
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, MAMBA_ROOT_PREFIX=str(ROOT / "stage2/mamba"), OMP_NUM_THREADS="6", MKL_NUM_THREADS="6",
               LD_PRELOAD=":".join(f"{SYS_GL}/{l}" for l in
                                   ("libGLdispatch.so.0", "libEGL.so.1", "libOpenGL.so.0", "libGL.so.1")),
               __EGL_VENDOR_LIBRARY_FILENAMES="/usr/share/glvnd/egl_vendor.d/10_nvidia.json",
               OPENAI_BASE_URL=f"http://127.0.0.1:{args.port}/v1", OPENAI_API_KEY="EMPTY", OPENAI_ENDPOINT="dummy",
               P2F_MODEL=args.model, P2F_BASE_URL=f"http://127.0.0.1:{args.port}/v1",
               P2F_TALK_HOOK="1" if "_t" in flags(cond)[1] else "0",
               P2F_ORACLE="state" if "_o" in flags(cond)[1] else "",
               P2F_ORACLE_MASK="1" if "_m" in flags(cond)[1] else "0",
               P2F_ORACLE_HINT="0" if "_n" in flags(cond)[1] else "1",
               P2F_SPEECH_ACTS={"raw": "0", "prompt": "prompt", "ours": "1", "ours2": "v5", "check": "check", "oracle": "oracle", "raw2": "0", "gate": "v5gate",
                                "ours3": "v5", "gate3": "v5gate", "oracle3": "oracle",
                                "full": "full", "full2": "full", "advice": "advice", "advice2": "advice",
                                "evu": "evu", "evu2": "evu", "state": "state", "state2": "state",
                                "raw3": "0", "raw4": "0", "state3": "state", "state4": "state"}[flags(cond)[0]])
    if SYS_GL != "/lib/x86_64-linux-gnu":
        env["LD_LIBRARY_PATH"] = ":".join(x for x in (SYS_GL, os.environ.get("LD_LIBRARY_PATH", "")) if x)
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
    chk = check_ids(log.read_text(errors="replace"), want)
    if not chk["ids_ok"]:  # wrong split, iterator drift, or episodes never finished (timeout / killed): all reported
        print(f"ERROR {cond} {sid}-{eid} (rc={rc}): {chk}", flush=True)
    res = {"cond": cond, "chunk": (sid, eid), "rc": rc, **chk,
           "unfinished_cause": ("timeout" if rc == "timeout" else f"exit {rc}" if rc else "") if chk["missing"] else ""}
    cfg = out / ".hydra/config.yaml"
    if cfg.exists():  # the effective Habitat/LLawCo config of this chunk
        import hashlib
        res["config_sha256"] = hashlib.sha256(cfg.read_bytes()).hexdigest()
    (out / "chunk_result.json").write_text(json.dumps(res))
    return res


def summarize(args) -> None:
    rows, errors = {}, {}
    for log in sorted(Path(args.out, args.short).glob("*/*/run.log")):
        cond = log.parts[-3]
        text = log.read_text(errors="replace")
        # episodes that crashed print this and are skipped: report per condition,
        # since a condition-dependent crash rate would bias the comparison
        errors[cond] = errors.get(cond, 0) + text.count("An error occurred while running the episode")
        for ep, m in parse_log(text).items():
            if (cond, ep) in rows:  # each episode must run once per condition (fixed iteration order)
                print(f"WARNING {cond}: episode {ep} appears in more than one chunk log")
            crashed = bool(m.get("crashed"))
            skipped = m.get("partner_skipped") and not crashed
            rows[(cond, ep)] = {"cond": cond, "episode": ep, "success": None if skipped else m.get("task_state_success"),
                                "progress": None if skipped else m.get("task_percent_complete"), "crashed": crashed,
                                **({"partner_skipped": True} if m.get("partner_skipped") else {})}
    rows = list(rows.values())
    Path(args.out, args.short, "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    by = {}
    for r in rows:
        by.setdefault(r["cond"], []).append(r)
    for cond, rs in sorted(by.items()):
        skipped = sum(bool(r.get("partner_skipped")) and not r["crashed"] for r in rs)
        eligible = [r for r in rs if not r.get("partner_skipped") or r["crashed"]]
        s = [r["success"] for r in eligible if r["success"] is not None]
        p = [r["progress"] for r in eligible if r["progress"] is not None]
        crashed = sum(r["crashed"] for r in eligible)
        note = f"; {skipped} ineligible for scripted transfer" if skipped else ""
        print(f"{args.short} {cond}: n={len(eligible)} success={sum(s) / max(1, len(s)):.3f} (crashed episodes count as "
              f"failures; {crashed} crashed) progress={sum(p) / max(1, len(p)):.3f} (completed episodes){note}")
    print("episode errors by condition:", errors)
    common = set.intersection(*[{r["episode"] for r in rs if not r.get("partner_skipped") or r["crashed"]}
                               for rs in by.values()]) if by else set()
    print(f"episodes finished under every condition: {len(common)}")


def main() -> int:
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
    ap.add_argument("--episodes", default="", help="comma-separated episode ids, one process each (debugging), "
                    "or @file with whitespace-separated ids")
    ap.add_argument("--confirm-test", action="store_true", help="authorize a scripted-partner run on p2f_test")
    ap.add_argument("--partner-outcomes", default="", help="Track B paired design: run every listed outcome "
                    "(e.g. on_time,delayed,fails,cancels) over the same episodes and arms, each in <out>/<outcome>")
    args = ap.parse_args()
    if args.episodes.startswith("@"):
        args.episodes = ",".join(Path(args.episodes[1:]).read_text().split())
    if not args.partner_outcomes:
        return run(args, ap)
    if not os.getenv("P2F_SCRIPTED_PARTNER") or os.getenv("P2F_PARTNER_OUTCOME"):
        ap.error("--partner-outcomes needs P2F_SCRIPTED_PARTNER and replaces P2F_PARTNER_OUTCOME")
    # Same episodes, arms and P2F_SEED under every outcome; pinned in each outcome's manifest and checked against
    # the sibling outcome directories, so a resume cannot silently break the pairing.
    ids = episode_ids(args.split)
    pairing = {"split": args.split, "seed": os.environ.get("P2F_SEED", "0"),  # the grid partner_check expects
               "episodes": ",".join(ids[i] for start, end in requested_chunks(args, len(ids))
                                   for i in range(start, end)),
               "chunking": "one per episode" if args.episodes else f"chunks of {args.chunk}",
               "conditions": args.conditions, "outcomes": args.partner_outcomes}
    codes = []
    for outcome in args.partner_outcomes.split(","):
        os.environ["P2F_PARTNER_OUTCOME"] = outcome
        codes.append(run(argparse.Namespace(**{**vars(args), "out": str(Path(args.out) / outcome),
                                               "pairing": pairing}), ap))
    os.environ.pop("P2F_PARTNER_OUTCOME")
    return max(code or 0 for code in codes)


def requested_chunks(args, total):
    """(start, end) file positions this invocation runs: chunks of --chunk from --from-episode up to --n, or one
    process per --episodes id (reruns of crashed ones; converted to file positions)."""
    n = min(args.n or total, total)
    if not args.episodes:
        return [(s, min(s + args.chunk, n)) for s in range(0, n, args.chunk) if s >= args.from_episode]
    pos = {e: i for i, e in enumerate(episode_ids(args.split))}
    bad = [x for x in args.episodes.split(",") if x.strip() not in pos]
    if bad:
        sys.exit(f"--episodes: not in {args.split}: {bad}")
    return [(i, i + 1) for i in sorted({pos[x.strip()] for x in args.episodes.split(",")})]


def check_siblings(mf, cur):
    """Paired outcomes: every <out>/<outcome>/<short> must share all pins except the outcome itself."""
    def pins(m):
        settings = {k: v for k, v in m.get("partner_settings", {}).items() if k != "P2F_PARTNER_OUTCOME"}
        return {k: settings if k == "partner_settings" else m.get(k) for k in PINNED}
    for sibling in sorted(mf.parents[1].parent.glob(f"*/{mf.parent.name}/manifest.json")):
        if sibling != mf:
            other = pins(json.loads(sibling.read_text()))
            diff = [k for k, v in pins(cur).items() if other[k] != v]
            if diff:
                sys.exit(f"refusing to run {mf.parent}: pairing pins differ from {sibling.parent}: {diff}")


def run(args, ap):
    if args.summary:
        return summarize(args)
    if os.getenv("P2F_SCRIPTED_PARTNER"):
        if args.split == "p2f_test" and not args.confirm_test:
            ap.error("scripted partners on p2f_test require --confirm-test")
        try:
            Settings.from_env()
        except ValueError as error:
            ap.error(str(error))
    for cond in args.conditions.split(","):
        check_arm(cond)
    mf = Path(args.out) / args.short / "manifest.json"
    try:
        cur = manifest(args)
    except ValueError as error:
        ap.error(str(error))
    if getattr(args, "pairing", None):
        cur["pairing"] = args.pairing
        check_siblings(mf, cur)
    if mf.exists():
        old = json.loads(mf.read_text())
        diff = [k for k in PINNED if old.get(k) != cur.get(k)]
        if diff:
            sys.exit(f"refusing to add to {mf.parent}: pins differ from its manifest: {diff}")
    else:
        mf.parent.mkdir(parents=True, exist_ok=True)
        mf.write_text(json.dumps(cur, indent=1))
    print("manifest:", json.dumps({k: cur[k] for k in ("llawco", "dataset", "repo_commit", "served_models", "decoding")}),
          flush=True)
    total = n_episodes(args.split)
    n = min(args.n or total, total)
    chunks = requested_chunks(args, total)
    if args.reverse:
        chunks = chunks[::-1]
    gpus = args.gpus.split(",")
    jobs = [(c, s, e) for s, e in chunks for c in args.conditions.split(",")]  # interleaved: paired early
    print(f"{len(jobs)} jobs: {n} of {total} {args.split} episodes x {args.conditions}, chunks of {args.chunk}, "
          f"GPUs {gpus}, {args.workers} workers", flush=True)
    with ThreadPoolExecutor(args.workers) as ex:
        futs = [ex.submit(run_chunk, args, c, s, e, gpus[i % len(gpus)]) for i, (c, s, e) in enumerate(jobs)]
        bad = 0
        for i, fut in enumerate(as_completed(futs), 1):
            r = fut.result()
            bad += r.get("ids_ok") is False
            print(f"[{i}/{len(jobs)}] {r}", flush=True)
    summarize(args)
    if bad:
        print(f"ERROR: {bad} chunks failed the episode check; do not analyze this directory as is", flush=True)
        return 2


if __name__ == "__main__":
    sys.exit(main())
