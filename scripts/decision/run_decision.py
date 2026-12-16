"""Evaluate Track A under every hidden outcome of each instance. The stub path runs on CPU without an LLM."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from p2f.decision import config as C
from p2f.decision.metrics import coordination_gaps, summarize_rows, table
from p2f.decision.run import CONDITIONS, STUBS, run_instance
from p2f.decision.scenarios import Instance, cover_strata, stratified_sample
from p2f.decision.solver import Solver
from p2f.llm.backend import make_llm
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import BaseScenario

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--conditions", nargs="+", help="Space- or comma-separated condition names")
    parser.add_argument("--stub", action="store_true")
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--confirm-test", action="store_true")
    size = parser.add_mutually_exclusive_group()
    size.add_argument("--limit", type=int)
    size.add_argument("--stratified", type=int, metavar="N", help="Smoke slice: up to N dev instances in whole pairs")
    size.add_argument("--cover-strata", action="store_true",
                      help="Pilot slice: a small pair-intact dev slice covering every populated joint stratum")
    parser.add_argument("--seeds", type=int, default=1, help="Number of repeats starting at seed 0")
    parser.add_argument("--track-record", choices=("explicit", "history"), default="explicit")
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "decision")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.split == "test" and not args.confirm_test:
        parser.error("--split test requires --confirm-test")
    if args.seeds < 1 or (args.limit is not None and args.limit < 1):
        parser.error("--seeds and --limit must be positive")
    if args.stratified is not None and (args.split != "dev" or args.stratified < 2):
        parser.error("--stratified requires the dev split and N >= 2")
    if args.cover_strata and args.split != "dev":
        parser.error("--cover-strata requires the dev split")
    allowed = (*STUBS, "true_pred") if args.stub else (*CONDITIONS, *STUBS)
    conditions = tuple(dict.fromkeys(name for group in args.conditions for name in group.split(","))) \
        if args.conditions else (STUBS if args.stub else CONDITIONS)
    if set(conditions) - set(allowed):
        parser.error(f"valid conditions for this run are {', '.join(allowed)}")
    needs_llm = any(name not in (*STUBS, "true_pred") for name in conditions)
    if needs_llm and not args.model:
        parser.error("--model is required for LLM conditions")

    bases = {b.id: b for b in load_jsonl(args.data / "bases.jsonl", BaseScenario)}
    items = load_jsonl(args.data / f"instances_{args.split}.jsonl", Instance)
    if args.cover_strata:
        items = cover_strata(items)
    else:
        items = stratified_sample(items, args.stratified) if args.stratified is not None else items[:args.limit]
    if not items or any(item.split != args.split or bases[item.base_id].split != args.split for item in items):
        parser.error("missing instances or inconsistent base and instance split")
    llms = [make_llm(args.model, args.base_url, cache_dir=ROOT / ".cache" / "decision", seed=seed)
            if needs_llm else None for seed in range(args.seeds)]
    rows = []
    for item in items:
        base = bases[item.base_id]
        solver = Solver(base, item)
        for seed, llm in enumerate(llms):
            for condition in conditions:
                rows.append(run_instance(base, item, condition, llm, seed=seed,
                                         track_record=args.track_record, solver=solver))

    summary = summarize_rows(rows)
    result = {"split": args.split, "model": args.model if needs_llm else None, "conditions": conditions,
              "track_record": args.track_record, "costs": vars(C.DEFAULT), "rows": rows, "summary": summary,
              "coordination_gaps": coordination_gaps(rows)}
    prefix = "stub" if args.stub else (args.model or "reference").replace("/", "_")
    dest = args.out or ROOT / "outputs" / "decision" / f"{prefix}_{args.split}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(result, indent=2) + "\n")
    report = "Mean regret / mean expected realized cost\n\n" + table(summary, conditions)
    if args.stub:
        dest.with_suffix(".md").write_text(report + "\n")
    print(f"{len(rows)} rollouts written to {dest}\n\n{report}")


if __name__ == "__main__":
    main()
