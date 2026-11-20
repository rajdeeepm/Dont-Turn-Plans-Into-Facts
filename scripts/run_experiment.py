"""Run probes and/or rollouts for one model over conditions and variants. Resumable.

    python scripts/run_experiment.py --model llama8b --base-url http://localhost:8000/v1 \
        --mode probes --split test --conditions all --workers 64

Results are appended to outputs/<model>/<mode>.jsonl; finished (variant, condition) pairs are skipped
on restart. LLM responses are also cached in .cache/<model>.sqlite.
"""

from __future__ import annotations

import argparse
import json
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from tqdm import tqdm

from p2f.agents.agent import CONDITIONS
from p2f.eval.episode import run_probes, run_rollout
from p2f.llm.backend import make_llm
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import BaseScenario, Variant


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url", default="http://localhost:8000/v1")
    ap.add_argument("--mode", choices=["probes", "rollouts"], required=True)
    ap.add_argument("--split", choices=["dev", "test", "all"], default="test")
    ap.add_argument("--conditions", default="all")
    ap.add_argument("--acts", default="all", help="comma-separated act types to include")
    ap.add_argument("--limit", type=int, default=0, help="max variants (0 = all), sampled reproducibly")
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--budget", type=int, default=12)
    ap.add_argument("--data", default="data/scenarios")
    ap.add_argument("--out", default="outputs")
    ap.add_argument("--cache", default=".cache")
    ap.add_argument("--tag", default="", help="suffix for the output file")
    ap.add_argument("--thinking", action="store_true", help="enable the model's thinking mode (subset experiment)")
    ap.add_argument("--load", choices=["low", "high"], default="low", help="coordination load of the variants")
    ap.add_argument("--variants", default="", help="explicit variants file name in --data (overrides --load)")
    ap.add_argument("--no-guided", action="store_true", help="no JSON grammar for probes/actions (parser stays guided)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--cache-tag", default="", help="separate cache file, for runs sharing a config in parallel")
    ap.add_argument("--tracker-url", default="", help="ours_learned: endpoint serving the learned tracker")
    ap.add_argument("--tracker-model", default="tracker", help="ours_learned: served name of the tracker")
    args = ap.parse_args()

    bases = {b.id: b for b in load_jsonl(Path(args.data) / "bases.jsonl", BaseScenario)}
    vfile = args.variants or ("variants.jsonl" if args.load == "low" else "variants_high.jsonl")
    variants = load_jsonl(Path(args.data) / vfile, Variant)
    if args.split != "all":
        variants = [v for v in variants if v.split == args.split]
    if args.acts != "all":
        keep = set(args.acts.split(","))
        variants = [v for v in variants if v.factors.act_type in keep]
    if args.limit:
        variants = random.Random(0).sample(variants, min(args.limit, len(variants)))
    conds = list(CONDITIONS) if args.conditions == "all" else args.conditions.split(",")

    llm = make_llm(args.model, args.base_url, args.cache, thinking=args.thinking, guided=not args.no_guided,
                   seed=args.seed)
    if args.cache_tag:  # same run name (results go to the same place), but a separate cache file
        llm = make_llm(args.model, args.base_url, args.cache, thinking=args.thinking, guided=not args.no_guided,
                       seed=args.seed, cache_name=f"{llm.name}-{args.cache_tag}")
    # The speech-act parser is part of the method and stays fixed: same model, thinking off, grammar on.
    parser_llm = make_llm(args.model, args.base_url, args.cache,
                          cache_name=f"{llm.name}-parser" + (f"-{args.cache_tag}" if args.cache_tag else "")) \
        if (args.thinking or args.no_guided or args.seed) else None
    if args.tracker_url:  # the learned tracker takes the parser's slot (thinking off, no grammar)
        from p2f.llm.backend import OpenAICompatLLM
        parser_llm = OpenAICompatLLM(args.tracker_model, base_url=args.tracker_url, guided=False, thinking=False,
                                     cache_path=Path(args.cache) / f"tracker-{args.tracker_model}.sqlite",
                                     name=f"tracker-{args.tracker_model}")
    suffix = ("_high" if args.load == "high" else "") + (f"_{args.tag}" if args.tag else "")
    out_path = Path(args.out) / llm.name / f"{args.mode}{suffix}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out_path.exists():
        for line in out_path.open():
            if line.strip():
                r = json.loads(line)
                done.add((r["variant"], r["condition"]))
    jobs = [(v, c) for v in variants for c in conds if (v.id, c) not in done]
    print(f"{len(jobs)} jobs ({len(done)} already done) -> {out_path}")

    lock = threading.Lock()
    fn = run_probes if args.mode == "probes" else run_rollout

    def work(v: Variant, c: str) -> dict:
        kw = {"budget": args.budget} if args.mode == "rollouts" else {}
        return fn(bases[v.base_id], v, c, llm, parser_llm=parser_llm, **kw)

    t0 = time.time()
    errors = 0
    with ThreadPoolExecutor(args.workers) as ex, out_path.open("a") as fh:
        futs = {ex.submit(work, v, c): (v.id, c) for v, c in jobs}
        for fut in tqdm(as_completed(futs), total=len(futs)):
            try:
                res = fut.result()
            except Exception as e:  # keep going; failed jobs are retried on the next run
                errors += 1
                print(f"ERROR {futs[fut]}: {e}")
                continue
            with lock:
                fh.write(json.dumps(res) + "\n")
                fh.flush()
    print(f"finished in {time.time() - t0:.0f}s; llm calls={llm.calls} cache hits={llm.cache_hits} errors={errors}")


if __name__ == "__main__":
    main()
