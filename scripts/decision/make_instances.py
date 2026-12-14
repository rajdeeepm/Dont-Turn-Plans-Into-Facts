"""Build the separate Track A bases and matched instance files (CPU only; parallel over bases)."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from p2f.decision import config as C
from p2f.decision.scenarios import base_key, counts, fresh_bases, generate_instances
from p2f.scenarios.expand import load_jsonl, save_jsonl
from p2f.scenarios.schema import BaseScenario

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-bases", type=int, default=C.BASE_COUNT)
    parser.add_argument("--seed", type=int, default=C.SEED)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--split", choices=("dev", "test", "both"), default="both")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "decision")
    args = parser.parse_args()
    if args.n_bases < 2:
        parser.error("--n-bases needs at least two")
    old = load_jsonl(ROOT / "data" / "scenarios" / "bases.jsonl", BaseScenario)
    bases = fresh_bases(args.n_bases, args.seed, {base_key(b) for b in old})
    splits = ("dev", "test") if args.split == "both" else (args.split,)
    with ProcessPoolExecutor(args.workers) as pool:
        instances = generate_instances([b for b in bases if b.split in splits], args.seed, pool.map)
    args.out.mkdir(parents=True, exist_ok=True)
    save_jsonl(bases, args.out / "bases.jsonl")
    for split in splits:
        items = [v for v in instances if v.split == split]
        save_jsonl(items, args.out / f"instances_{split}.jsonl")
        stats = counts(items)
        stats["bases"] = sum(b.split == split for b in bases)
        print(f"{split}\n{json.dumps(stats, indent=2, sort_keys=True)}")


if __name__ == "__main__":
    main()
